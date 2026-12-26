"""Controlled transport fixtures; no production model or datasets required."""

import math

from backend.app.services.inference import MODEL_VERSION


class StubEngine:
    model_version = MODEL_VERSION

    def __init__(self):
        self.calls = []

    def analyze(self, text, input_type="article", top_k=5):
        self.calls.append((text, input_type, top_k))
        intercept = math.log(4)
        return {"prediction": "fake", "display_label": "Potentially misleading",
                "score": {"value": .8, "type": "calibrated_probability" if input_type == "article" else "uncalibrated_probability", "class": "fake"},
                "model_version": MODEL_VERSION, "input_type": input_type,
                "evaluation_status": "evaluated" if input_type == "article" else "experimental",
                "explanation_version": "linear-local-v1", "recommendation": "Further verification required",
                "warnings": ["This prediction is not factual verification.", "Controlled unit fixture; no production inference."],
                "explanation": {"method": "linear_local_contribution", "status": "no_matching_features", "reference_class": "fake",
                                "units": "pre_calibration_log_odds", "sign_convention": "Positive supports fake.",
                                "features": [], "highlights": [], "offsets": "Unicode code points", "offset_mapping": "verified",
                                "highlight_contribution_scope": "document_feature_total_not_per_occurrence",
                                "details": {"intercept": intercept, "active_feature_count": 0, "nonzero_contribution_count": 0,
                                            "all_feature_contribution_sum": 0., "displayed_feature_contribution_sum": 0.,
                                            "omitted_feature_contribution_sum": 0., "raw_decision_score": intercept,
                                            "reconstructed_raw_score": intercept, "reconstruction_absolute_error": 0.,
                                            "raw_prediction": "fake", "calibration_changed_prediction": False,
                                            "sigmoid_a": -1., "sigmoid_b": 0., "calibrated_probability_fake": .8,
                                            "sigmoid_probability_absolute_error": 0., "text_truncated": False,
                                            "learned_model_state_unchanged": True}}}
