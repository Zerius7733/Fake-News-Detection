"""Train majority/TF-IDF baselines on train; select on validation. Holdouts are forbidden."""

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import time
import warnings
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import scipy
import sklearn
import threadpoolctl
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, log_loss
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from audit_isot import checksum, fingerprint, normalise


ALLOWED_SPLITS = ("train", "validation")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def install_holdout_guard(processed):
    """Fail closed if any code in this process opens calibration/test dataset files."""
    protected = {os.path.normcase(os.path.abspath(processed / f"{split}.jsonl"))
                 for split in ("calibration", "test")}
    observed = set()

    def guard(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
        if path in protected:
            raise PermissionError("Calibration/test file access is forbidden during baseline training")
        for split in ALLOWED_SPLITS:
            if path == os.path.normcase(os.path.abspath(processed / f"{split}.jsonl")):
                observed.add(split)

    sys.addaudithook(guard)
    return observed


def read_split(root, config, metadata, split):
    require(split in ALLOWED_SPLITS, "Only train and validation may be opened")
    path = root / config["processed_directory"] / f"{split}.jsonl"
    relative = str(path.relative_to(root)).replace("\\", "/")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == metadata["output_sha256"][relative], f"Changed {split} snapshot")
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    require(bool(rows), f"Empty {split}")
    ids, groups, bodies, texts, labels = set(), set(), set(), [], []
    for row in rows:
        require(row["dataset_version"] == config["dataset_version"] and row["input_type"] == "article", "Wrong dataset/task")
        label = row["label_binary"]
        require(type(label) is int and label in (0, 1), "Invalid binary label")
        require(row["label_original"] == {0: "real", 1: "fake"}[label], "Label mapping mismatch")
        require(isinstance(row["text_original"], str) and normalise(row["text_original"]), "Empty article")
        body = fingerprint(normalise(row["text_original"]))
        require(row["record_id"] not in ids and body not in bodies, f"Duplicates within {split}")
        ids.add(row["record_id"])
        bodies.add(body)
        groups.add(row["duplicate_group_id"])
        texts.append(row["text_original"])
        labels.append(label)
    require(set(labels) == {0, 1}, "Both classes are required")
    for label, name in [(0, "real"), (1, "fake")]:
        require(labels.count(label) == metadata["class_targets"][name][split], "Class count differs from frozen split")
    return {"texts": texts, "y": np.asarray(labels, dtype=np.int64),
            "ids": [row["record_id"] for row in rows], "id_set": ids, "groups": groups, "bodies": bodies,
            "sha256": hashlib.sha256(raw).hexdigest()}


def metrics(y, predicted, probabilities):
    probabilities = np.asarray(probabilities)
    require(probabilities.shape == (len(y), 2), "Expected probabilities for [real, fake]")
    require(np.isfinite(probabilities).all() and ((probabilities >= 0) & (probabilities <= 1)).all(), "Invalid probabilities")
    require(np.allclose(probabilities.sum(axis=1), 1), "Probabilities must sum to one")
    return {"accuracy": float(accuracy_score(y, predicted)),
            "macro_f1": float(f1_score(y, predicted, labels=[0, 1], average="macro", zero_division=0)),
            "per_class": classification_report(y, predicted, labels=[0, 1], target_names=["real", "fake"],
                                               output_dict=True, zero_division=0),
            "confusion_matrix": confusion_matrix(y, predicted, labels=[0, 1]).tolist(),
            "confusion_matrix_label_order": ["real", "fake"],
            "uncalibrated_brier_fake": float(np.mean((probabilities[:, 1] - y) ** 2)),
            "uncalibrated_log_loss": float(log_loss(y, probabilities, labels=[0, 1]))}


def validation_output(model, validation):
    start = time.perf_counter()
    predicted = model.predict(validation["texts"])
    probabilities = model.predict_proba(validation["texts"])
    require(model.classes_.tolist() == [0, 1], "Unexpected model class order")
    require(np.array_equal(predicted, np.asarray(model.classes_)[probabilities.argmax(axis=1)]), "Prediction/probability mismatch")
    return predicted, probabilities, time.perf_counter() - start


def train_candidates(train, validation, config):
    start = time.perf_counter()
    majority = DummyClassifier(strategy="most_frequent", random_state=config["seed"])
    majority.fit(train["texts"], train["y"])
    pred, proba, seconds = validation_output(majority, validation)
    majority_result = {"model": "majority_class", "majority_label": int(majority.classes_[majority.class_prior_.argmax()]),
                       "metrics": metrics(validation["y"], pred, proba), "validation_predict_and_proba_seconds": seconds}
    print(f"Majority validation: accuracy={majority_result['metrics']['accuracy']:.6f}, macro-F1={majority_result['metrics']['macro_f1']:.6f}", flush=True)
    trials, best_model, best_key, best_result = [], None, None, None
    for ngram in config["ngram_ranges"]:
        print(f"Fitting TF-IDF {ngram} on TRAIN only", flush=True)
        vectorizer = TfidfVectorizer(**config["vectorizer"], ngram_range=tuple(ngram), dtype=np.float64)
        vector_start = time.perf_counter()
        x_train = vectorizer.fit_transform(train["texts"])
        x_val = vectorizer.transform(validation["texts"])
        vector_seconds = time.perf_counter() - vector_start
        for c in config["C_values"]:
            for weight in config["class_weights"]:
                classifier = LogisticRegression(**config["classifier"], C=c, class_weight=weight,
                                                random_state=config["seed"])
                fit_start = time.perf_counter()
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always", ConvergenceWarning)
                    classifier.fit(x_train, train["y"])
                fit_seconds = time.perf_counter() - fit_start
                converged = not any(issubclass(w.category, ConvergenceWarning) for w in caught)
                pred = classifier.predict(x_val)
                proba = classifier.predict_proba(x_val)
                result = {"trial_id": len(trials) + 1, "ngram_range": ngram, "C": c, "class_weight": weight,
                          "feature_count": len(vectorizer.vocabulary_), "converged": converged,
                          "n_iter": classifier.n_iter_.tolist(), "classifier_fit_seconds": fit_seconds,
                          "tfidf_fit_transform_seconds": vector_seconds, "metrics": metrics(validation["y"], pred, proba)}
                trials.append(result)
                # Iteration order gives deterministic preference to the simpler configuration on exact metric ties.
                key = (result["metrics"]["macro_f1"], result["metrics"]["accuracy"])
                if converged and (best_key is None or key > best_key):
                    best_key, best_result = key, result
                    best_model = Pipeline([("tfidf", vectorizer), ("classifier", classifier)])
                print(f"Trial {result['trial_id']:02}: ngram={ngram} C={c} weight={weight} macro-F1={key[0]:.6f} accuracy={key[1]:.6f} converged={converged}", flush=True)
        del x_train, x_val
    require(best_model is not None, "No converged classifier candidate")
    return majority, majority_result, best_model, best_result, trials, time.perf_counter() - start


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def run(root, config_path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    processed = root / config["processed_directory"]
    require(processed.resolve().is_relative_to((root / "data/processed").resolve()), "Unexpected processed directory")
    observed = install_holdout_guard(processed)
    metadata_path = root / config["dataset_metadata"]
    require(checksum(metadata_path) == config["dataset_metadata_sha256"], "Dataset metadata changed")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    require(metadata["dataset_version"] == config["dataset_version"], "Wrong dataset version")
    train = read_split(root, config, metadata, "train")
    val = read_split(root, config, metadata, "validation")
    for field in ("id_set", "groups", "bodies"):
        require(not train[field] & val[field], f"Train/validation {field} overlap")
    with threadpool_limits(limits=1):
        majority, majority_result, selected, best, trials, elapsed = train_candidates(train, val, config)
        pred, proba, inference_seconds = validation_output(selected, val)
    artifact_dir = root / config["artifact_directory"]
    report_dir = root / config["report_directory"]
    require(artifact_dir.resolve().is_relative_to((root / "artifacts").resolve()) and
            report_dir.resolve().is_relative_to((root / "reports").resolve()), "Output directory outside intended root")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    parity = {}
    for name, model in [("majority", majority), ("tfidf_logistic_regression", selected)]:
        path = artifact_dir / f"{name}.joblib"
        joblib.dump(model, path, compress=3)
        loaded = joblib.load(path)
        before_pred, before_proba, _ = validation_output(model, val)
        after_pred, after_proba, _ = validation_output(loaded, val)
        require(np.array_equal(before_pred, after_pred) and np.allclose(before_proba, after_proba, rtol=0, atol=1e-12),
                f"Saved/loaded predictions differ: {name}")
        parity[name] = True
    with (report_dir / "validation_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["record_id", "label_binary", "majority_prediction", "lr_prediction", "lr_uncalibrated_probability_fake"])
        dummy_pred = majority.predict(val["texts"])
        for i, record_id in enumerate(val["ids"]):
            writer.writerow([record_id, int(val["y"][i]), int(dummy_pred[i]), int(pred[i]), float(proba[i, 1])])
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    versions = {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                "scikit-learn": sklearn.__version__, "joblib": joblib.__version__, "threadpoolctl": threadpoolctl.__version__}
    result = {
        "run_id": config["run_id"], "dataset_version": config["dataset_version"], "evaluation_split": "validation",
        "training_records": len(train["y"]), "validation_records": len(val["y"]),
        "training_class_counts": {str(k): int(v) for k, v in Counter(train["y"].tolist()).items()},
        "majority": majority_result, "selected_logistic_regression": best, "trials": trials,
        "selection_rule": "Highest validation macro F1, then accuracy; exact ties keep first grid configuration (unigrams, lower C, no weighting first). Nonconverged candidates ineligible.",
        "training_wall_seconds": elapsed, "selected_validation_predict_and_proba_seconds": inference_seconds,
        "calibration_fitted": False, "test_evaluated": False, "dataset_files_opened": sorted(observed),
        "calibration_and_test_open_guard": "enabled; any open attempt raises PermissionError",
        "input_sha256": {"train": train["sha256"], "validation": val["sha256"], "dataset_metadata": checksum(metadata_path)},
        "config_sha256": checksum(config_path), "training_script_sha256": checksum(Path(__file__)),
        "git_revision": revision, "versions": versions, "hardware": {"system": platform.system(), "machine": platform.machine(),
                                                                        "processor": platform.processor(), "thread_limit": 1},
        "save_load_prediction_parity": parity,
        "limitations": "Validation used for model selection; not final test performance, calibrated confidence, factual verification or demonstrated short-claim/source-independent generalisation.",
    }
    require(observed == {"train", "validation"}, "Unexpected dataset access log")
    write_json(report_dir / "validation_metrics.json", result)
    manifest = {
        "model_version": config["run_id"], "dataset_version": config["dataset_version"], "selected_model": "tfidf_logistic_regression",
        "label_mapping": {"real": 0, "fake": 1}, "class_order": [0, 1], "model_input": "raw article body text only",
        "accepted_input_types": ["article", "claim"], "evaluated_input_types": ["article"],
        "evaluation_scope": "validation-only model selection; article test evaluation pending, claims experimental",
        "probability_type": "uncalibrated_probability", "calibration_fitted": False, "test_evaluated": False,
        "selected_configuration": {k: best[k] for k in ("trial_id", "ngram_range", "C", "class_weight", "feature_count")},
        "training_configuration": config, "versions": versions, "input_sha256": result["input_sha256"],
        "code_sha256": {"train_baseline.py": checksum(Path(__file__)), "audit_isot.py": checksum(Path(__file__).with_name("audit_isot.py"))},
        "artifacts": {name: checksum(artifact_dir / name) for name in ["majority.joblib", "tfidf_logistic_regression.joblib"]},
        "validation_metrics": str((report_dir / "validation_metrics.json").relative_to(root)).replace("\\", "/"),
        "save_load_prediction_parity": parity,
    }
    write_json(artifact_dir / "manifest.json", manifest)
    print(json.dumps({"majority": majority_result["metrics"], "selected_lr": best, "holdout_access": "blocked", "artifacts": str(artifact_dir)}, indent=2), flush=True)
    return result


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=root / "research/configs/baseline_v1.json")
    args = parser.parse_args()
    run(root, args.config)


if __name__ == "__main__":
    main()
