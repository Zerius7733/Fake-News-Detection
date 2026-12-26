"""Assess sigmoid calibration out of fold, fit on full calibration data; never open test."""

import argparse
import csv
import hashlib
import json
import os
import platform
import sys
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, log_loss
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from audit_isot import checksum, fingerprint, normalise


def require(condition, message):
    if not condition:
        raise ValueError(message)


def install_calibration_guard(processed):
    protected = {os.path.normcase(os.path.abspath(processed / f"{name}.jsonl"))
                 for name in ("train", "validation", "test")}
    calibration = os.path.normcase(os.path.abspath(processed / "calibration.jsonl"))
    observed = set()

    def guard(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
        if path in protected:
            raise PermissionError("Only calibration dataset access is allowed in this stage; test is forbidden")
        if path == calibration:
            observed.add("calibration")

    sys.addaudithook(guard)
    return observed


def calibration_data(root, config, metadata):
    path = root / config["processed_directory"] / "calibration.jsonl"
    raw = path.read_bytes()
    expected = metadata["output_sha256"][str(path.relative_to(root)).replace("\\", "/")]
    require(hashlib.sha256(raw).hexdigest() == expected, "Calibration snapshot changed")
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    ids, bodies, texts, labels, groups = set(), set(), [], [], []
    for row in rows:
        require(row["dataset_version"] == config["dataset_version"] and row["input_type"] == "article", "Wrong calibration task/version")
        y = row["label_binary"]
        require(type(y) is int and y in (0, 1) and row["label_original"] == {0: "real", 1: "fake"}[y], "Wrong label mapping")
        require(isinstance(row["text_original"], str) and normalise(row["text_original"]), "Blank calibration body")
        body = fingerprint(normalise(row["text_original"]))
        require(row["record_id"] not in ids and body not in bodies, "Repeated calibration record/body")
        ids.add(row["record_id"])
        bodies.add(body)
        texts.append(row["text_original"])
        labels.append(y)
        groups.append(row["duplicate_group_id"])
    require(set(labels) == {0, 1}, "Both classes required")
    for value, name in [(0, "real"), (1, "fake")]:
        require(labels.count(value) == metadata["class_targets"][name]["calibration"], "Calibration class counts differ")
    return rows, np.asarray(texts, dtype=object), np.asarray(labels), np.asarray(groups), expected


def reliability_bins(target, probability, count=10):
    target, probability = np.asarray(target), np.asarray(probability)
    require(len(target) == len(probability) and len(target) > 0, "Nonempty paired observations required")
    require(np.isfinite(probability).all() and ((probability >= 0) & (probability <= 1)).all(), "Invalid probabilities")
    require(type(count) is int and count > 0, "Positive bin count required")
    indices = np.minimum((probability * count).astype(int), count - 1)
    bins = []
    for i in range(count):
        mask = indices == i
        bins.append({"lower": i / count, "upper": (i + 1) / count, "count": int(mask.sum()),
                     "mean_probability": float(probability[mask].mean()) if mask.any() else None,
                     "observed_fraction": float(target[mask].mean()) if mask.any() else None})
    ece = sum(b["count"] * abs(b["mean_probability"] - b["observed_fraction"])
              for b in bins if b["count"]) / len(target)
    return bins, float(ece)


def probability_metrics(y, probabilities, bin_count=10):
    y, probabilities = np.asarray(y), np.asarray(probabilities)
    require(probabilities.shape == (len(y), 2) and set(y) <= {0, 1}, "Binary class order must be [real, fake]")
    require(np.isfinite(probabilities).all() and ((probabilities >= 0) & (probabilities <= 1)).all()
            and np.allclose(probabilities.sum(axis=1), 1), "Invalid probability distribution")
    predicted = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    correct = predicted == y
    bins, ece = reliability_bins(y, probabilities[:, 1], bin_count)
    top_bins, top_ece = reliability_bins(correct, confidence, bin_count)
    high = confidence >= .9
    return {"brier_fake": float(np.mean((probabilities[:, 1] - y) ** 2)),
            "log_loss": float(log_loss(y, probabilities, labels=[0, 1])),
            "fake_class_ece_10_uniform_bins": ece, "confidence_ece_10_uniform_bins": top_ece,
            "accuracy": float(accuracy_score(y, predicted)),
            "macro_f1": float(f1_score(y, predicted, labels=[0, 1], average="macro", zero_division=0)),
            "confusion_matrix_real_fake": confusion_matrix(y, predicted, labels=[0, 1]).tolist(),
            "mean_predicted_confidence": float(confidence.mean()),
            "confidence_minus_accuracy": float(confidence.mean() - correct.mean()),
            "mean_confidence_correct": float(confidence[correct].mean()) if correct.any() else None,
            "mean_confidence_incorrect": float(confidence[~correct].mean()) if (~correct).any() else None,
            "errors": int((~correct).sum()), "high_confidence_0_90_records": int(high.sum()),
            "high_confidence_0_90_errors": int((high & ~correct).sum()),
            "fake_probability_reliability_bins": bins, "confidence_reliability_bins": top_bins}


def fitted_state(model):
    """Fingerprint learned vocabulary/IDF/coefficient state, not just the on-disk model."""
    vectorizer, classifier = model.named_steps["tfidf"], model.named_steps["classifier"]
    vocabulary = {key: int(value) for key, value in vectorizer.vocabulary_.items()}
    digest = hashlib.sha256(json.dumps(vocabulary, sort_keys=True).encode())
    for array in [vectorizer.idf_, classifier.coef_, classifier.intercept_, classifier.classes_]:
        digest.update(np.ascontiguousarray(array).tobytes())
    return digest.hexdigest()


def fit_sigmoid(base, texts, y):
    # FrozenEstimator prevents refitting the selected training-only TF-IDF/classifier.
    return CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid", ensemble=False).fit(texts, y)


def cross_fitted_probabilities(base, texts, y, groups, folds=5, seed=42):
    require(type(folds) is int and folds >= 2, "At least two folds required")
    require(all(n >= folds for n in Counter(y.tolist()).values()), "Insufficient calibration class counts")
    splitter = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=seed)
    out, assigned = np.full((len(y), 2), np.nan), np.full(len(y), -1)
    details = []
    for fold, (fit, heldout) in enumerate(splitter.split(texts, y, groups)):
        require(set(groups[fit]).isdisjoint(groups[heldout]), "Calibration fold group leakage")
        require(set(y[fit]) == {0, 1} and set(y[heldout]) == {0, 1}, "Each fold needs both classes")
        require(np.all(assigned[heldout] == -1), "Repeated out-of-fold predictions")
        calibrated = fit_sigmoid(base, texts[fit], y[fit])
        require(calibrated.classes_.tolist() == [0, 1], "Unexpected calibrated class order")
        out[heldout] = calibrated.predict_proba(texts[heldout])
        assigned[heldout] = fold
        details.append({"fold": fold, "calibrator_fit_records": len(fit), "heldout_records": len(heldout),
                        "fit_class_counts": {str(k): int(v) for k, v in Counter(y[fit].tolist()).items()},
                        "heldout_class_counts": {str(k): int(v) for k, v in Counter(y[heldout].tolist()).items()},
                        "fit_groups": len(set(groups[fit])), "heldout_groups": len(set(groups[heldout])),
                        "group_overlap": 0})
        print(f"Calibration fold {fold + 1}/{folds}: fit {len(fit)}, held out {len(heldout)}, group overlap 0", flush=True)
    require(np.isfinite(out).all() and np.all(assigned >= 0), "Incomplete OOF coverage")
    return out, assigned, details


def save_plot(path, before, after, raw_prob, oof_prob):
    cache = Path(__file__).resolve().parents[1] / "tmp/matplotlib"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), layout="constrained")
    styles = [(before, "Before", "#1e3a8a"), (after, "Sigmoid (out of fold)", "#b45309")]
    for ax, field, title, xlabel, ylabel in [
        (axes[0], "fake_probability_reliability_bins", "Fake-class probability reliability", "Mean predicted P(fake)", "Observed fake fraction"),
        (axes[1], "confidence_reliability_bins", "Predicted-class confidence reliability", "Mean predicted confidence", "Observed accuracy")]:
        ax.plot([0, 1], [0, 1], "--", color="#64748b", linewidth=1, label="Perfect calibration")
        for result, label, colour in styles:
            bins = [b for b in result[field] if b["count"]]
            ax.plot([b["mean_probability"] for b in bins], [b["observed_fraction"] for b in bins],
                    "o-", color=colour, linewidth=1.4, markersize=4, label=label)
        ax.set(xlabel=xlabel, ylabel=ylabel, title=title, xlim=(0, 1), ylim=(0, 1))
        ax.grid(alpha=.18)
        ax.legend(fontsize=8)
    bins = np.linspace(.5, 1, 11)
    axes[2].hist(raw_prob.max(axis=1), bins=bins, histtype="step", linewidth=1.8, color="#1e3a8a", label="Before")
    axes[2].hist(oof_prob.max(axis=1), bins=bins, histtype="step", linewidth=1.8, color="#b45309", label="Sigmoid (out of fold)")
    axes[2].set(title="Predicted-class confidence distribution", xlabel="Confidence", ylabel="Articles", xlim=(.5, 1))
    axes[2].legend(fontsize=8)
    axes[2].grid(alpha=.18)
    fig.suptitle("ISOT calibration diagnostics: 3,828 articles, grouped 5-fold assessment; test unopened", fontsize=12)
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return matplotlib.__version__


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def run(root, config_path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    require(config["method"] == "sigmoid" and config["folds"] == 5, "Frozen protocol requires sigmoid and five folds")
    processed = root / config["processed_directory"]
    require(processed.resolve().is_relative_to((root / "data/processed").resolve()), "Wrong processed root")
    observed = install_calibration_guard(processed)
    for relative, expected in config["required_input_sha256"].items():
        require(checksum(root / relative) == expected, f"Input changed: {relative}")
    metadata = json.loads((root / config["dataset_metadata"]).read_text(encoding="utf-8"))
    source_manifest = json.loads((root / config["source_manifest"]).read_text(encoding="utf-8"))
    rows, texts, y, groups, calibration_hash = calibration_data(root, config, metadata)
    base = joblib.load(root / config["source_model"])
    require(base.classes_.tolist() == [0, 1] and source_manifest["calibration_fitted"] is False, "Expected uncalibrated binary source")
    initial_state = fitted_state(base)
    with threadpool_limits(limits=1):
        raw_prob = base.predict_proba(texts)
        original_scores = base.decision_function(texts)
        oof_prob, fold_ids, fold_details = cross_fitted_probabilities(base, texts, y, groups, config["folds"], config["seed"])
        final = fit_sigmoid(base, texts, y)
        final_prob = final.predict_proba(texts)
        require(fitted_state(base) == initial_state and np.array_equal(base.decision_function(texts), original_scores),
                "Frozen source model state changed")
    before, oof, in_sample = [probability_metrics(y, probabilities) for probabilities in [raw_prob, oof_prob, final_prob]]
    artifact_dir, report_dir = root / config["artifact_directory"], root / config["report_directory"]
    require(artifact_dir.resolve().is_relative_to((root / "artifacts").resolve()) and
            report_dir.resolve().is_relative_to((root / "reports").resolve()), "Wrong output root")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    artifact = artifact_dir / "calibrated_model.joblib"
    joblib.dump(final, artifact, compress=3)
    loaded = joblib.load(artifact)
    reloaded_prob = loaded.predict_proba(texts)
    require(np.array_equal(loaded.predict(texts), final_prob.argmax(axis=1)) and
            np.allclose(reloaded_prob, final_prob, rtol=0, atol=1e-12), "Calibration save/load parity failed")
    with (report_dir / "calibration_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["record_id", "duplicate_group_id", "label_binary", "assessment_fold",
                         "raw_p_fake", "oof_calibrated_p_fake", "full_fit_calibrated_p_fake"])
        for i, row in enumerate(rows):
            writer.writerow([row["record_id"], row["duplicate_group_id"], int(y[i]), int(fold_ids[i]),
                             float(raw_prob[i, 1]), float(oof_prob[i, 1]), float(final_prob[i, 1])])
    plot_version = save_plot(report_dir / "reliability.png", before, oof, raw_prob, oof_prob)
    require(observed == {"calibration"}, "Unexpected data access")
    result = {"run_id": config["run_id"], "dataset_version": config["dataset_version"], "method": "sigmoid",
              "assessment": "Grouped five-fold cross-fitted sigmoid probabilities on the calibration split; frozen base classifier. Final sigmoid separately fitted to the whole calibration split.",
              "calibration_records": len(rows), "calibration_groups": len(set(groups)),
              "class_counts": {str(k): int(v) for k, v in Counter(y.tolist()).items()},
              "before_uncalibrated": before, "after_out_of_fold": oof,
              "full_fit_calibration_diagnostics_in_sample_not_independent": in_sample,
              "folds": fold_details, "binning": "10 equal-width bins, left-inclusive/right-exclusive except 1.0 in last bin; empty bins excluded from ECE",
              "oof_prediction_label_changes": int((raw_prob.argmax(axis=1) != oof_prob.argmax(axis=1)).sum()),
              "final_fit_prediction_label_changes": int((raw_prob.argmax(axis=1) != final_prob.argmax(axis=1)).sum()),
              "base_model_state_unchanged": True, "base_learned_state_sha256": initial_state,
              "save_load_prediction_parity": True, "dataset_files_opened": sorted(observed), "test_evaluated": False,
              "test_file_access_guard": "enabled; train/validation/test data opens forbidden",
              "input_sha256": {**config["required_input_sha256"], "calibration.jsonl": calibration_hash},
              "script_sha256": checksum(Path(__file__)), "config_sha256": checksum(config_path),
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scikit-learn": sklearn.__version__,
                           "joblib": joblib.__version__, "matplotlib": plot_version},
              "limits": "OOF assessment covers fold-fitted calibrators, not independent evaluation of the final full-fit artifact. Test pending; article-domain only, no claim or publisher-independent confidence guarantee. ECE depends on bins/sample size."}
    for relative, expected in config["required_input_sha256"].items():
        require(checksum(root / relative) == expected, "Source artifact/metadata changed during calibration")
    require(checksum(processed / "calibration.jsonl") == calibration_hash, "Calibration data changed")
    write_json(report_dir / "calibration_metrics.json", result)
    manifest = {"model_version": config["run_id"], "dataset_version": config["dataset_version"],
                "source_model_version": source_manifest["model_version"], "class_order": [0, 1], "label_mapping": {"real": 0, "fake": 1},
                "method": "sigmoid", "calibration_fitted": True, "calibration_fit_records": len(rows),
                "calibration_supported_input_types": ["article"], "experimental_input_types": ["claim"],
                "probability_type_for_articles": "calibrated_probability", "claim_calibration_validated": False,
                "evaluation_scope": "Grouped OOF assessment within calibration split; final full-fit calibrator independent test evaluation pending",
                "test_evaluated": False, "base_model_refitted": False, "base_model": config["source_model"],
                "base_model_state_sha256": initial_state, "calibration_configuration": config,
                "metrics": str((report_dir / "calibration_metrics.json").relative_to(root)).replace("\\", "/"),
                "artifact": {"file": artifact.name, "sha256": checksum(artifact)},
                "input_sha256": result["input_sha256"], "code_sha256": {"calibrate.py": checksum(Path(__file__)),
                                                                        "audit_isot.py": checksum(Path(__file__).with_name("audit_isot.py"))},
                "versions": result["versions"], "save_load_prediction_parity": True}
    write_json(artifact_dir / "manifest.json", manifest)
    print(json.dumps({"before": {k: v for k, v in before.items() if not k.endswith("bins")},
                      "after_oof": {k: v for k, v in oof.items() if not k.endswith("bins")},
                      "base_unchanged": True, "test_unopened": True}, indent=2), flush=True)
    return result


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=root / "research/configs/calibration_v1.json")
    run(root, parser.parse_args().config)
