"""Faithful local explanations for the frozen calibrated TF-IDF/linear classifier.

No fitting, corpus access, model selection or probability-threshold changes.
Usable as ``from research.explain import FrozenTextExplainer`` or as a CLI.
"""

import argparse
import bisect
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.pipeline import Pipeline


LABELS = {0: "real", 1: "fake"}
DISPLAY = {"real": "Likely reliable", "fake": "Potentially misleading"}
EXPLANATION_VERSION = "linear-local-v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def install_dataset_guard(root):
    """CLI/demo guard: explanation is inference on supplied text, not another corpus run."""
    protected = [os.path.normcase(os.path.abspath(root / directory)) + os.sep
                 for directory in ["data/raw", "data/processed"]]

    def guard(event, args):
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
            if any(path.startswith(directory) for directory in protected):
                raise PermissionError("Explanation inference cannot open raw or processed dataset files")

    sys.addaudithook(guard)


def pipeline_state(pipeline):
    require(isinstance(pipeline, Pipeline) and set(pipeline.named_steps) == {"tfidf", "classifier"}, "Unsupported base pipeline")
    vectorizer, classifier = pipeline.named_steps["tfidf"], pipeline.named_steps["classifier"]
    # Explicit learned/configuration state omits process-local inference identity caches.
    digest = hashlib.sha256(joblib.hash([vectorizer.get_params(deep=False), classifier.get_params(deep=False)], hash_name="sha1").encode())
    vocabulary = {word: int(index) for word, index in vectorizer.vocabulary_.items()}
    digest.update(json.dumps(vocabulary, sort_keys=True, separators=(",", ":")).encode())
    for values in [vectorizer.idf_, classifier.coef_, classifier.intercept_, classifier.classes_]:
        array = np.ascontiguousarray(values)
        digest.update(str((array.shape, array.dtype.str)).encode())
        digest.update(array.tobytes())
    return digest.hexdigest()


def find_occurrences(vectorizer, text, selected_features):
    """Map supported analyzer features to original Unicode code-point spans, or fail closed."""
    params = vectorizer.get_params(deep=False)
    if (params["analyzer"] != "word" or params["strip_accents"] is not None or
            params["preprocessor"] is not None or params["tokenizer"] is not None or params["stop_words"] is not None):
        return {}, "unavailable: custom/unsupported preprocessing; feature values remain valid"
    pattern = re.compile(params["token_pattern"])
    if pattern.groups:
        return {}, "unavailable: capturing-group token offsets are unsupported"
    matches = list(pattern.finditer(text))
    tokens = [match.group().lower() if params["lowercase"] else match.group() for match in matches]
    actual_tokens = vectorizer.build_tokenizer()(vectorizer.build_preprocessor()(text))
    if tokens != actual_tokens:
        return {}, "unavailable: Unicode preprocessing changes original token alignment"
    occurrences = {name: [] for name in selected_features}
    for n in range(params["ngram_range"][0], params["ngram_range"][1] + 1):
        for i in range(len(tokens) - n + 1):
            name = " ".join(tokens[i:i + n])
            if name in occurrences:
                start, end = matches[i].start(), matches[i + n - 1].end()
                occurrences[name].append({"start": start, "end": end, "text": text[start:end]})
    # Check multiplicity against the actual fitted analyzer, rather than substring matching.
    from collections import Counter
    actual_counts = Counter(vectorizer.build_analyzer()(text))
    if any(len(spans) != actual_counts[name] or not spans for name, spans in occurrences.items()):
        return {}, "unavailable: feature occurrence verification failed"
    return occurrences, "verified"


def nonoverlapping_highlights(features):
    """Greedy strongest-document-feature-first display; all features/occurrences are retained separately."""
    candidates = []
    for feature in features:
        for span in feature["occurrences"]:
            candidates.append({**span, "feature": feature["feature"], "contribution": feature["contribution"],
                               "supports_class": feature["supports_class"],
                               "contribution_scope": "document_feature_total_not_per_occurrence"})
    candidates.sort(key=lambda span: (-abs(span["contribution"]), -(span["end"] - span["start"]), span["start"], span["feature"]))
    starts, accepted = [], []
    for span in candidates:
        position = bisect.bisect_left(starts, span["start"])
        if position and accepted[position - 1]["end"] > span["start"]:
            continue
        if position < len(accepted) and accepted[position]["start"] < span["end"]:
            continue
        starts.insert(position, span["start"])
        accepted.insert(position, span)
    return accepted


class FrozenTextExplainer:
    """Read-only adapter returning the planned shared result and explanation contract."""

    def __init__(self, root=None, config_path=None):
        root = Path(root) if root else Path(__file__).resolve().parents[1]
        config_path = Path(config_path) if config_path else root / "research/configs/explanations_v1.json"
        self.config = json.loads(config_path.read_text(encoding="utf-8"))
        require(self.config["explanation_version"] == EXPLANATION_VERSION, "Unsupported explanation version")
        self.root = root
        for relative, expected in self.config["required_input_sha256"].items():
            require(file_hash(root / relative) == expected, f"Frozen input checksum mismatch: {relative}")
        base = joblib.load(root / self.config["base_model"])
        calibrated = joblib.load(root / self.config["calibrated_model"])
        evaluation = json.loads((root / self.config["test_evaluation_manifest"]).read_text(encoding="utf-8"))
        require(evaluation["test_evaluated"] is True and evaluation["fitting_and_tuning_performed"] is False, "Missing frozen evaluation provenance")
        self._initialise(base, calibrated, self.config["model_version"])

    @classmethod
    def from_models(cls, base, calibrated, model_version="synthetic-test-model"):
        """Dependency injection for small synthetic unit fixtures; does not fit either estimator."""
        result = cls.__new__(cls)
        result._initialise(base, calibrated, model_version)
        return result

    def _initialise(self, base, calibrated, model_version):
        require(isinstance(calibrated, CalibratedClassifierCV) and calibrated.method == "sigmoid" and
                len(calibrated.calibrated_classifiers_) == 1, "Only the single frozen sigmoid artifact is supported")
        require(base.classes_.tolist() == calibrated.classes_.tolist() == [0, 1], "Expected real=0/fake=1 class ordering")
        entry = calibrated.calibrated_classifiers_[0]
        require(isinstance(entry.estimator, FrozenEstimator) and len(entry.calibrators) == 1, "Expected a frozen binary sigmoid")
        require(pipeline_state(base) == pipeline_state(entry.estimator.estimator), "Explanation base differs from calibrated artifact's base")
        self._base, self._calibrated, self._sigmoid = base, calibrated, entry.calibrators[0]
        self._vectorizer, self._classifier = base.named_steps["tfidf"], base.named_steps["classifier"]
        require(self._vectorizer.analyzer == "word", "Word/phrase explanations require a word analyzer")
        self._names = self._vectorizer.get_feature_names_out()
        require(self._classifier.coef_.shape == (1, len(self._names)) and self._classifier.intercept_.shape == (1,), "Expected binary linear coefficients")
        require(np.isfinite(self._classifier.coef_).all() and np.isfinite(self._classifier.intercept_).all()
                and np.isfinite(self._vectorizer.idf_).all(), "Nonfinite learned model parameters")
        require(np.isfinite([self._sigmoid.a_, self._sigmoid.b_]).all() and self._sigmoid.a_ < 0,
                "Expected an increasing sigmoid; raw sign labels would be misleading otherwise")
        self.model_version = model_version
        self._initial_state = self._state()

    def _state(self):
        embedded = self._calibrated.calibrated_classifiers_[0].estimator.estimator
        return joblib.hash([pipeline_state(self._base), pipeline_state(embedded), self._sigmoid.a_, self._sigmoid.b_,
                           self._calibrated.classes_, self._calibrated.method], hash_name="sha1")

    def analyze(self, text, input_type="article", top_k=5):
        require(isinstance(text, str) and bool(text.strip()), "Provide nonempty text")
        require(input_type in ("article", "claim"), "input_type must be article or claim")
        require(type(top_k) is int and 1 <= top_k <= 50, "top_k must be an integer from 1 to 50 (display count only)")
        require(self._state() == self._initial_state, "Frozen model state changed before explanation")
        x = self._vectorizer.transform([text]).tocsr()
        require(np.isfinite(x.data).all() and (x.data >= 0).all(), "Invalid TF-IDF values")
        score = float(self._classifier.decision_function(x)[0])
        intercept = float(self._classifier.intercept_[0])
        features = []
        for index, value in zip(x.indices, x.data):
            contribution = float(value * self._classifier.coef_[0, index])
            if contribution:
                features.append({"feature": str(self._names[index]), "tfidf_value": float(value),
                                 "coefficient": float(self._classifier.coef_[0, index]), "contribution": contribution,
                                 "supports_class": "fake" if contribution > 0 else "real"})
        total = math.fsum(f["contribution"] for f in features)
        reconstruction = intercept + total
        require(math.isclose(reconstruction, score, rel_tol=1e-10, abs_tol=1e-10), "Local contributions fail to reconstruct decision score")
        probabilities = self._calibrated.predict_proba([text])[0]
        require(np.isfinite(probabilities).all() and (probabilities >= 0).all() and
                (probabilities <= 1).all() and np.isclose(probabilities.sum(), 1), "Invalid calibrated probabilities")
        mapped_probability = float(self._sigmoid.predict(np.asarray([score]))[0])
        require(math.isclose(mapped_probability, float(probabilities[1]), abs_tol=1e-12, rel_tol=1e-12), "Sigmoid/base score mismatch")
        prediction_index = int(probabilities.argmax())
        prediction = LABELS[prediction_index]
        raw_prediction = LABELS[int(score > 0)]
        ordered = sorted(features, key=lambda feature: (-abs(feature["contribution"]), feature["feature"]))
        supporting = [f for f in ordered if f["supports_class"] == prediction][:top_k]
        opposing = [f for f in ordered if f["supports_class"] != prediction][:top_k]
        selected = [{**f, "relation_to_prediction": "supports"} for f in supporting] + [
            {**f, "relation_to_prediction": "opposes"} for f in opposing]
        occurrences, mapping_status = find_occurrences(self._vectorizer, text, {f["feature"] for f in selected})
        for feature in selected:
            feature["occurrences"] = occurrences.get(feature["feature"], [])
            feature["occurrence_count"] = len(feature["occurrences"]) if mapping_status == "verified" else None
        highlights = nonoverlapping_highlights(selected)
        displayed_sum = math.fsum(f["contribution"] for f in selected)
        warnings = ["This prediction is not factual verification.",
                    "Textual contributions explain the pre-calibration model score, not factual evidence or percentages of confidence."]
        if input_type == "claim":
            warnings.append("Claims are experimental: article-fitted sigmoid calibration was applied, but claim calibration/performance is not validated.")
        else:
            warnings.append("Probability assessment covers the ISOT article setting; unfamiliar sources may differ.")
        if x.nnz == 0:
            warnings.append("No learned textual features matched. The output comes from the intercept and sigmoid, not textual evidence.")
        elif not features:
            warnings.append("Matched features have zero linear contribution. The output comes from the intercept and sigmoid.")
        if mapping_status != "verified":
            warnings.append("Feature offsets are unavailable; show the ranked feature list without inline highlights.")
        if raw_prediction != prediction:
            warnings.append("The frozen sigmoid changed the final class relative to the raw score; feature signs retain their raw-score orientation.")
        require(self._state() == self._initial_state, "Frozen model state changed during explanation")
        return {
            "prediction": prediction, "display_label": DISPLAY[prediction],
            "score": {"value": float(probabilities[prediction_index]), "type": "calibrated_probability" if input_type == "article" else "uncalibrated_probability",
                      "class": prediction},
            "model_version": self.model_version, "input_type": input_type,
            "evaluation_status": "evaluated" if input_type == "article" else "experimental",
            "explanation_version": EXPLANATION_VERSION,
            "explanation": {
                "method": "linear_local_contribution", "status": "available" if features else ("no_matching_features" if x.nnz == 0 else "no_nonzero_contributions"),
                "reference_class": "fake", "units": "pre_calibration_log_odds",
                "sign_convention": "Positive raises the raw fake-class score; negative raises the raw real-class score.",
                "features": selected, "highlights": highlights, "offsets": "zero-based Unicode code points; exclusive end; original submitted text",
                "offset_mapping": mapping_status,
                "highlight_contribution_scope": "Each highlight references the whole-document feature total. Never sum repeated/overlapping highlight references or treat them as independent occurrence effects.",
                "details": {
                    "intercept": intercept, "active_feature_count": int(x.nnz), "nonzero_contribution_count": len(features),
                    "all_feature_contribution_sum": total, "displayed_feature_contribution_sum": displayed_sum,
                    "omitted_feature_contribution_sum": total - displayed_sum,
                    "raw_decision_score": score, "reconstructed_raw_score": reconstruction,
                    "reconstruction_absolute_error": abs(reconstruction - score),
                    "raw_prediction": raw_prediction, "calibration_changed_prediction": raw_prediction != prediction,
                    "sigmoid_a": float(self._sigmoid.a_), "sigmoid_b": float(self._sigmoid.b_),
                    "calibrated_probability_fake": float(probabilities[1]),
                    "sigmoid_probability_absolute_error": abs(mapped_probability - float(probabilities[1])),
                    "text_truncated": False, "learned_model_state_unchanged": True}},
            "recommendation": "Further verification required", "warnings": warnings}


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text")
    source.add_argument("--text-file", type=Path, help="UTF-8 user input; dataset files are forbidden")
    parser.add_argument("--input-type", choices=["article", "claim"], default="article")
    parser.add_argument("--top-k", type=int, default=5, help="Features per direction; presentation only")
    parser.add_argument("--config", type=Path, default=root / "research/configs/explanations_v1.json")
    args = parser.parse_args()
    install_dataset_guard(root)
    explainer = FrozenTextExplainer(root, args.config)
    text = args.text if args.text is not None else args.text_file.read_text(encoding="utf-8")
    print(json.dumps(explainer.analyze(text, args.input_type, args.top_k), ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
