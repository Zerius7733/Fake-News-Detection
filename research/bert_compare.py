"""Train and use an offline article classifier with frozen BERT Mini embeddings."""

import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
import torch
from huggingface_hub import snapshot_download
from transformers import BertModel, BertTokenizer, set_seed

from audit_isot import checksum
from calibrate import calibration_data, fit_sigmoid, probability_metrics
from explain import FrozenTextExplainer
from train_baseline import metrics, read_split, require


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "research/configs/bert_mini_v1.json"
CLASSES = ["real", "fake"]


@torch.inference_mode()
def embed(texts, tokenizer, encoder, device, chunk_size, batch_size):
    """Each content token contributes once, regardless of its chunk's length."""
    capacity = chunk_size - 2  # BERT adds [CLS] and [SEP] to each chunk.
    sums = np.zeros((len(texts), encoder.config.hidden_size), dtype=np.float32)
    counts = np.zeros(len(texts), dtype=np.int64)

    def accumulate(chunks, owners, lengths):
        batch = tokenizer.pad({"input_ids": chunks}, return_tensors="pt")
        inputs = {name: tensor.to(device) for name, tensor in batch.items()}
        hidden = encoder(**inputs).last_hidden_state
        positions = torch.arange(hidden.shape[1], device=device)
        ends = torch.tensor(lengths, device=device)
        content_mask = (positions > 0) & (positions <= ends[:, None])
        totals = (hidden * content_mask.unsqueeze(-1)).sum(dim=1).float().cpu().numpy()
        np.add.at(sums, owners, totals)
        np.add.at(counts, owners, lengths)

    chunks, owners, lengths = [], [], []
    for start in range(0, len(texts), batch_size):
        page = list(texts[start:start + batch_size])
        token_lists = tokenizer(page, add_special_tokens=False, truncation=False, verbose=False)["input_ids"]
        for index, ids in enumerate(token_lists, start=start):
            require(bool(ids), "Article produced no BERT tokens")
            for offset in range(0, len(ids), capacity):
                tokens = ids[offset:offset + capacity]
                chunks.append([tokenizer.cls_token_id, *tokens, tokenizer.sep_token_id])
                owners.append(index)
                lengths.append(len(tokens))
                if len(chunks) == batch_size:
                    accumulate(chunks, owners, lengths)
                    chunks, owners, lengths = [], [], []
    if chunks:
        accumulate(chunks, owners, lengths)
    require(np.isfinite(sums).all(), "Nonfinite BERT embeddings")
    return sums / counts[:, None], counts


def block_frozen_test(processed):
    target = (processed / "test.jsonl").resolve()

    def guard(event, args):
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            if Path(os.fsdecode(args[0])).resolve() == target:
                raise PermissionError("The frozen ISOT test may not be opened for the BERT experiment")

    sys.addaudithook(guard)


def fit(root, config, artifact, device):
    local = artifact / "local"
    require(not local.exists(), f"Run already exists: {local}")
    metadata_path = root / config["dataset_metadata"]
    require(checksum(metadata_path) == config["dataset_metadata_sha256"], "Dataset metadata checksum mismatch")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    block_frozen_test(root / config["processed_directory"])
    set_seed(config["seed"])
    started = time.perf_counter()
    checkpoint = root / "tmp/bert-mini-checkpoint"
    expected_files = config["checkpoint_sha256"]
    if not all((checkpoint / name).is_file() for name in expected_files):
        snapshot_download(
            config["checkpoint"], revision=config["checkpoint_revision"],
            allow_patterns=list(expected_files), local_dir=checkpoint,
        )
    for name, expected in expected_files.items():
        require(checksum(checkpoint / name) == expected, f"Upstream checkpoint checksum mismatch: {name}")
    tokenizer = BertTokenizer.from_pretrained(checkpoint, local_files_only=True)
    encoder = BertModel.from_pretrained(
        checkpoint, local_files_only=True, use_safetensors=False, weights_only=True,
    ).to(device).eval()
    require(3 <= config["max_chunk_tokens"] <= encoder.config.max_position_embeddings, "Invalid BERT chunk limit")

    def features(texts):
        result, counts = embed(texts, tokenizer, encoder, device, config["max_chunk_tokens"], config["batch_size"])
        return result, int(counts.max()), int((counts > config["max_chunk_tokens"] - 2).sum())

    train = read_split(root, config, metadata, "train")
    validation = read_split(root, config, metadata, "validation")
    rows, texts, labels, groups, calibration_sha = calibration_data(root, config, metadata)
    require(train["groups"].isdisjoint(validation["groups"])
            and (train["groups"] | validation["groups"]).isdisjoint(groups), "Development group overlap")
    print(f"Encoding {len(train['y'])} training articles on {device}", file=sys.stderr, flush=True)
    train_features, train_max, train_chunked = features(train["texts"])
    with threadpool_limits(limits=1):
        classifier = LogisticRegression(max_iter=1000, random_state=config["seed"]).fit(train_features, train["y"])
    print(f"Encoding {len(rows)} calibration articles", file=sys.stderr, flush=True)
    calibration_features, calibration_max, calibration_chunked = features(texts)
    calibrated = fit_sigmoid(classifier, calibration_features, labels)
    print(f"Encoding {len(validation['y'])} validation articles", file=sys.stderr, flush=True)
    validation_start = time.perf_counter()
    validation_features, validation_max, validation_chunked = features(validation["texts"])
    raw = classifier.predict_proba(validation_features)
    probabilities = calibrated.predict_proba(validation_features)
    validation_seconds = time.perf_counter() - validation_start
    report = {
        "scope": "ISOT development validation; external test pending",
        "split_records": {"train": len(train["y"]), "calibration": len(rows), "validation": len(validation["y"])},
        "max_content_tokens": {"train": train_max, "calibration": calibration_max, "validation": validation_max},
        "chunked_articles": {"train": train_chunked, "calibration": calibration_chunked, "validation": validation_chunked},
        "validation": {
            "uncalibrated": probability_metrics(validation["y"], raw),
            "sigmoid": probability_metrics(validation["y"], probabilities),
            "per_class": metrics(validation["y"], probabilities.argmax(axis=1), probabilities)["per_class"],
            "embedding_and_scoring_seconds": validation_seconds,
        },
        "total_seconds": time.perf_counter() - started,
    }

    artifact.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="bert-mini-", dir=root / "tmp") as work:
        staged = Path(work) / "model"
        encoder.to("cpu").save_pretrained(staged)
        tokenizer.save_pretrained(staged)
        joblib.dump(calibrated, staged / "classifier.joblib")
        manifest = {
            "configuration": config, "script_sha256": checksum(Path(__file__)),
            "code_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
            "split_manifest_sha256": checksum(root / config["split_manifest"]),
            "split_sha256": {"train": train["sha256"], "validation": validation["sha256"], "calibration": calibration_sha},
            "python": platform.python_version(),
            "dependencies": {name: version(name) for name in ("torch", "transformers", "numpy", "scikit-learn", "joblib")},
            "hardware": torch.cuda.get_device_name(device) if device.type == "cuda" else platform.processor(),
            "peak_cuda_memory_bytes": torch.cuda.max_memory_allocated(device) if device.type == "cuda" else None,
            "label_mapping": {"real": 0, "fake": 1},
            "calibration_method": "sigmoid on dedicated ISOT article calibration split",
            "artifacts": {path.name: checksum(path) for path in sorted(staged.iterdir()) if path.is_file()},
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        staged.rename(local)
        copyfile(local / "manifest.json", artifact / "manifest.json")
    output = root / "reports/metrics" / config["run_id"] / "validation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return {"model": config["run_id"], "validation": report["validation"]["sigmoid"], "report": str(output.relative_to(root))}


def compare(text, artifact, config, device):
    require(text.strip() and len(text) <= 100_000, "Submit 1 to 100,000 characters of article text")
    artifact = artifact / "local"
    require(artifact.is_dir(), "Run bert_compare.py train to create the local BERT artifact")
    manifest = json.loads((artifact / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["configuration"] == config, "BERT experiment configuration mismatch")
    for name, expected in manifest["artifacts"].items():
        require(Path(name).name == name and checksum(artifact / name) == expected, f"BERT checksum mismatch: {name}")
    tokenizer = BertTokenizer.from_pretrained(artifact, local_files_only=True)
    encoder = BertModel.from_pretrained(artifact, local_files_only=True, use_safetensors=True).to(device).eval()
    classifier = joblib.load(artifact / "classifier.joblib")
    embeddings, counts = embed([text], tokenizer, encoder, device, config["max_chunk_tokens"], config["batch_size"])
    probabilities = classifier.predict_proba(embeddings)[0]
    prediction = int(probabilities.argmax())
    baseline = FrozenTextExplainer(root=ROOT).analyze(text, "article")
    return {
        "bert": {
            "model_version": config["run_id"], "prediction": CLASSES[prediction],
            "display_label": ("Likely reliable", "Potentially misleading")[prediction],
            "score": {"value": float(probabilities[prediction]), "type": "calibrated_probability", "class": CLASSES[prediction]},
            "article_content_tokens": int(counts[0]),
        },
        "tfidf": {key: baseline[key] for key in ("model_version", "prediction", "display_label", "score")},
        "recommendation": "Further verification required",
        "scope": "ISOT article calibration only. Unfamiliar publishers have not been evaluated.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("train", help="Fit the BERT comparison on the ISOT development splits")
    predict = commands.add_parser("compare", help="Compare both classifiers on one article")
    predict.add_argument("article", type=Path, help="UTF-8 text file")
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    device = torch.device(("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device)
    artifact = ROOT / "artifacts/models" / config["run_id"]
    if args.command == "train":
        result = fit(ROOT, config, artifact, device)
    else:
        result = compare(args.article.read_text(encoding="utf-8-sig"), artifact, config, device)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
