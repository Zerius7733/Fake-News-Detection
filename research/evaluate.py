"""Evaluate three checksum-pinned frozen artifacts on test only; fitting is forbidden."""

import argparse
import copy
import csv
import hashlib
import json
import os
import platform
import sys
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import sklearn
from sklearn.metrics import classification_report
from threadpoolctl import threadpool_limits

from audit_isot import checksum, fingerprint, normalise
from calibrate import probability_metrics


def require(condition, message):
    if not condition:
        raise ValueError(message)


def install_test_only_guard(processed):
    prohibited = {os.path.normcase(os.path.abspath(processed / f"{s}.jsonl"))
                  for s in ("train", "validation", "calibration")}
    test = os.path.normcase(os.path.abspath(processed / "test.jsonl"))
    observed = set()

    def guard(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
        if path in prohibited:
            raise PermissionError("Frozen test evaluation cannot open train/validation/calibration data")
        if path == test:
            observed.add("test")

    sys.addaudithook(guard)
    return observed


def estimator_nodes(model):
    queue, seen = [model], set()
    while queue:
        item = queue.pop()
        if id(item) in seen:
            continue
        seen.add(id(item))
        yield item
        for name in ("estimator", "calibrated_classifiers_", "calibrators", "named_steps"):
            child = getattr(item, name, None)
            if isinstance(child, dict):
                queue.extend(child.values())
            elif isinstance(child, (list, tuple)):
                queue.extend(child)
            elif child is not None:
                queue.append(child)


def frozen_state(model):
    # TfidfVectorizer refreshes this id(None)/id(stop_words) cache after unpickling
    # in another process. Exclude it on a COPY; include actual stop words, fitted
    # vocabulary, IDF, classifier/calibrator weights and all other state.
    snapshot = copy.deepcopy(model)
    for item in estimator_nodes(snapshot):
        vars(item).pop("_stop_words_id", None)
    return joblib.hash(snapshot, hash_name="sha1")


@contextmanager
def forbid_fitting(model):
    """Block fitting on the artifact and nested pipeline/frozen/calibration estimators."""
    with ExitStack() as stack:
        for item in estimator_nodes(model):
            for name in ("fit", "partial_fit", "fit_transform", "fit_predict"):
                if callable(getattr(item, name, None)):
                    stack.enter_context(patch.object(item, name, side_effect=RuntimeError("Fitting forbidden during frozen test evaluation")))
        yield


def test_data(root, config, metadata):
    path = root / config["processed_directory"] / "test.jsonl"
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    relative = str(path.relative_to(root)).replace("\\", "/")
    require(sha == config["expected_test_sha256"] == metadata["output_sha256"][relative], "Changed test snapshot")
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    ids, bodies, texts, labels, groups = set(), set(), [], [], set()
    for row in rows:
        require(row["dataset_version"] == config["dataset_version"] and row["input_type"] == "article", "Wrong test task/version")
        label = row["label_binary"]
        require(type(label) is int and label in (0, 1) and row["label_original"] == {0: "real", 1: "fake"}[label], "Wrong test label")
        require(isinstance(row["text_original"], str) and normalise(row["text_original"]), "Blank test text")
        body = fingerprint(normalise(row["text_original"]))
        require(row["record_id"] not in ids and body not in bodies, "Repeated test ID/body")
        ids.add(row["record_id"])
        bodies.add(body)
        groups.add(row["duplicate_group_id"])
        texts.append(row["text_original"])
        labels.append(label)
    require(set(labels) == {0, 1}, "Both test classes required")
    for value, name in [(0, "real"), (1, "fake")]:
        require(labels.count(value) == metadata["class_targets"][name]["test"], "Wrong frozen test class counts")
    return rows, np.asarray(texts, dtype=object), np.asarray(labels), len(groups), sha


def evaluate_model(model, texts, y):
    initial = frozen_state(model)
    with forbid_fitting(model):
        probabilities = model.predict_proba(texts)
        predictions = model.predict(texts)
        require(model.classes_.tolist() == [0, 1], "Unexpected class order")
        require(np.array_equal(predictions, probabilities.argmax(axis=1)), "Frozen prediction rule differs from class probabilities")
    require(frozen_state(model) == initial, "Learned model state/configuration changed")
    result = probability_metrics(y, probabilities)
    result["per_class"] = classification_report(y, predictions, labels=[0, 1], target_names=["real", "fake"],
                                                 output_dict=True, zero_division=0)
    result["model_state_sha1"] = initial
    result["model_state_unchanged"] = True
    result["state_check_ignored_cache"] = "TfidfVectorizer._stop_words_id (process-local object identity only)"
    return result, predictions, probabilities


def save_plot(path, results):
    cache = Path(__file__).resolve().parents[1] / "tmp/matplotlib"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8), layout="constrained")
    labels = {"majority": "Majority", "uncalibrated": "Uncalibrated LR", "calibrated": "Frozen sigmoid LR"}
    colours = {"majority": "#64748b", "uncalibrated": "#1e3a8a", "calibrated": "#b45309"}
    for ax, key, title, xlabel, ylabel in [
        (axes[0], "fake_probability_reliability_bins", "Fake-class probability reliability", "Mean predicted P(fake)", "Observed fake fraction"),
        (axes[1], "confidence_reliability_bins", "Predicted-class confidence reliability", "Mean predicted confidence", "Observed accuracy")]:
        ax.plot([0, 1], [0, 1], "--", color="#94a3b8", label="Perfect calibration")
        for name, result in results.items():
            bins = [b for b in result[key] if b["count"]]
            ax.plot([b["mean_probability"] for b in bins], [b["observed_fraction"] for b in bins],
                    "o-", color=colours[name], markersize=4, linewidth=1.4, label=labels[name])
        ax.set(title=title, xlabel=xlabel, ylabel=ylabel, xlim=(-.02, 1.02), ylim=(-.02, 1.02))
        ax.grid(alpha=.18)
        ax.legend(fontsize=8)
    fig.suptitle("Frozen models: final ISOT article test (3,827 records); no fitting or threshold tuning", fontsize=11)
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return matplotlib.__version__


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def run(root, config_path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    require(config["protocol"] == "frozen_test_no_tuning_v1", "Unsupported evaluation protocol")
    processed = root / config["processed_directory"]
    require(processed.resolve().is_relative_to((root / "data/processed").resolve()), "Wrong input root")
    observed = install_test_only_guard(processed)
    for path, sha in config["required_input_sha256"].items():
        require(checksum(root / path) == sha, f"Frozen input changed: {path}")
    metadata = json.loads((root / config["dataset_metadata"]).read_text(encoding="utf-8"))
    split_check = json.loads((root / config["split_verification"]).read_text(encoding="utf-8"))
    require(split_check["passed"] and split_check["cross_split_fresh_near_pairs"] == 0, "Frozen split audit not passed")
    # All artifacts are loaded before labels are opened; no fitting/selection functions are called.
    models = {name: joblib.load(root / path) for name, path in config["models"].items()}
    require(set(models) == {"majority", "uncalibrated", "calibrated"}, "Exactly three frozen models required")
    rows, texts, y, group_count, test_hash = test_data(root, config, metadata)
    results, predictions, probabilities = {}, {}, {}
    with threadpool_limits(limits=1):
        for name, model in models.items():
            results[name], predictions[name], probabilities[name] = evaluate_model(model, texts, y)
            m = results[name]
            print(f"{name}: test accuracy={m['accuracy']:.6f}, macro-F1={m['macro_f1']:.6f}, Brier={m['brier_fake']:.8f}, log-loss={m['log_loss']:.8f}", flush=True)
    report_dir, artifact_dir = root / config["report_directory"], root / config["evaluation_directory"]
    require(report_dir.resolve().is_relative_to((root / "reports").resolve()) and
            artifact_dir.resolve().is_relative_to((root / "artifacts/evaluations").resolve()), "Wrong output root")
    report_dir.mkdir(parents=True, exist_ok=True)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    with (report_dir / "test_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["record_id", "label_binary"] + [field for name in models for field in (f"{name}_prediction", f"{name}_p_fake")])
        for i, row in enumerate(rows):
            writer.writerow([row["record_id"], int(y[i])] +
                            [value for name in models for value in (int(predictions[name][i]), float(probabilities[name][i, 1]))])
    plot_version = save_plot(report_dir / "test_reliability.png", results)
    for path, sha in config["required_input_sha256"].items():
        require(checksum(root / path) == sha, "Frozen source changed during evaluation")
    require(checksum(processed / "test.jsonl") == test_hash, "Test file contents changed")
    require(observed == {"test"}, "Unexpected evaluation dataset access")
    output = {"run_id": config["run_id"], "dataset_version": config["dataset_version"], "split": "test",
              "test_records": len(rows), "test_groups": group_count,
              "class_counts": {str(k): int(v) for k, v in Counter(y.tolist()).items()}, "results": results,
              "calibrated_vs_uncalibrated_label_changes": int((predictions["calibrated"] != predictions["uncalibrated"]).sum()),
              "dataset_files_opened": sorted(observed), "fit_methods_disabled": True,
              "models_refitted": False, "thresholds_tuned": False, "model_selection_from_test": False,
              "decision_rule": "Preserved artifact predict; checked against class-order [real,fake] argmax (0.5 binary boundary, ties to real)",
              "input_sha256": {**config["required_input_sha256"], "test.jsonl": test_hash},
              "script_sha256": checksum(Path(__file__)), "config_sha256": checksum(config_path),
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scikit-learn": sklearn.__version__,
                           "joblib": joblib.__version__, "matplotlib": plot_version},
              "limits": "Final held-out estimate for this ISOT lexical-grouped split, not factual verification, short-claim evaluation, publisher-held-out evaluation or guaranteed future-domain confidence. Do not retune against these test results."}
    write_json(report_dir / "test_metrics.json", output)
    manifest = {"evaluation_version": config["run_id"], "evaluation_completed": True, "test_evaluated": True,
                "dataset_version": config["dataset_version"], "configuration": config,
                "input_sha256": output["input_sha256"], "script_sha256": output["script_sha256"],
                "model_states_unchanged": True, "fitting_and_tuning_performed": False,
                "metrics": str((report_dir / "test_metrics.json").relative_to(root)).replace("\\", "/"),
                "result_sha256": {name: checksum(report_dir / name) for name in ["test_metrics.json", "test_predictions.csv", "test_reliability.png"]}}
    write_json(artifact_dir / "manifest.json", manifest)
    print(json.dumps({"records": len(rows), "dataset_access": sorted(observed), "fitting": False, "tuning": False,
                      "label_changes_after_sigmoid": output["calibrated_vs_uncalibrated_label_changes"]}, indent=2), flush=True)
    return output


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=root / "research/configs/test_evaluation_v1.json")
    run(root, parser.parse_args().config)
