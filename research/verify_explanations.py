"""Verify the explanation adapter against frozen production artifacts on synthetic text only."""

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import joblib

from evaluate import forbid_fitting
from explain import FrozenTextExplainer, file_hash, install_dataset_guard


EXAMPLES = [
    ("article", "The committee published its report after reviewing the available evidence. Officials said further research is needed."),
    ("article", "BREAKING: A shocking secret report claims everyone has been deceived. Share this story before it disappears."),
    ("article", "😀 Officials said the report was released. Officials said the report was released."),
    ("article", "İstanbul officials said the report was released."),
    ("article", "zzxyunseenwordqq"),
    ("claim", "The committee published a report."),
]


def main():
    root = Path(__file__).resolve().parents[1]
    install_dataset_guard(root)
    engine = FrozenTextExplainer(root)
    base = joblib.load(root / engine.config["base_model"])
    calibrated = joblib.load(root / engine.config["calibrated_model"])
    examples, checks = [], []
    for input_type, text in EXAMPLES:
        with forbid_fitting(engine._base), forbid_fitting(engine._calibrated):
            result = engine.analyze(text, input_type)
        probabilities = calibrated.predict_proba([text])[0]
        assert result["prediction"] == ["real", "fake"][int(calibrated.predict([text])[0])]
        assert math.isclose(result["score"]["value"], float(probabilities.max()), abs_tol=1e-12)
        vec, classifier = base.named_steps["tfidf"], base.named_steps["classifier"]
        x = vec.transform([text])
        expected_score = float((x @ classifier.coef_.T)[0, 0] + classifier.intercept_[0])
        details = result["explanation"]["details"]
        assert math.isclose(details["raw_decision_score"], expected_score, abs_tol=1e-12)
        assert math.isclose(details["intercept"] + details["displayed_feature_contribution_sum"] +
                            details["omitted_feature_contribution_sum"], expected_score, abs_tol=1e-12)
        counts = Counter(vec.build_analyzer()(text))
        for feature in result["explanation"]["features"]:
            assert counts[feature["feature"]] > 0
            index = vec.vocabulary_[feature["feature"]]
            assert math.isclose(feature["contribution"], float(x[0, index] * classifier.coef_[0, index]), abs_tol=1e-12)
            if result["explanation"]["offset_mapping"] == "verified":
                assert feature["occurrence_count"] == counts[feature["feature"]]
                for occurrence in feature["occurrences"]:
                    assert text[occurrence["start"]:occurrence["end"]] == occurrence["text"]
        spans = result["explanation"]["highlights"]
        assert all(a["end"] <= b["start"] for a, b in zip(spans, spans[1:]))
        assert engine.analyze(text, input_type, top_k=1)["score"] == result["score"]
        examples.append({"example_kind": "authored synthetic input; no ground-truth label or real-news verification",
                         "input_text": text, "result": result})
        checks.append({"input_sha256": hashlib.sha256(text.encode()).hexdigest(), "input_type": input_type,
                       "prediction_parity": True, "local_value_and_full_score_reconstruction": True,
                       "offset_mapping": result["explanation"]["offset_mapping"], "explanation_status": result["explanation"]["status"],
                       "reconstruction_absolute_error": details["reconstruction_absolute_error"]})
        print(f"Checked {len(checks)}/{len(EXAMPLES)} synthetic inputs", flush=True)
    for relative, expected in engine.config["required_input_sha256"].items():
        assert file_hash(root / relative) == expected
    out = root / "reports/explanations/linear-local-v1"
    out.mkdir(parents=True, exist_ok=True)
    (out / "examples.json").write_text(json.dumps(examples, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    verification = {"passed": True, "production_artifact_synthetic_examples": len(checks), "checks": checks,
                    "all_frozen_model_and_provenance_checksums_unchanged": True, "dataset_files_opened": [],
                    "model_fitting_performed": False, "threshold_or_model_tuning_performed": False,
                    "runtime_fitting_methods_blocked_during_examples": True,
                    "script_sha256": file_hash(root / "research/explain.py"), "verification_script_sha256": file_hash(Path(__file__)),
                    "config_sha256": file_hash(root / "research/configs/explanations_v1.json"),
                    "examples_sha256": file_hash(out / "examples.json")}
    (out / "verification.json").write_text(json.dumps(verification, indent=2) + "\n", encoding="utf-8")
    print("Production-artifact parity, feature arithmetic, offsets, model checksums and no-corpus checks passed.", flush=True)


if __name__ == "__main__":
    main()
