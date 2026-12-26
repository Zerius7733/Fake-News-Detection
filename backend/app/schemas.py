"""Typed request, result, readiness, catalogue and error contracts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StrictBool, StrictStr, field_validator, model_validator


Label = Literal["real", "fake"]
InputType = Literal["article", "claim"]
EvaluationStatus = Literal["evaluated", "experimental"]
Nonnegative = Annotated[int, Field(strict=True, ge=0)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class AnalyzeRequest(Contract):
    text: StrictStr = Field(min_length=1, description="Original text; configured character and HTTP-body limits also apply. Never trimmed before inference.")
    input_type: InputType
    model: StrictStr = Field(default="default", min_length=1, max_length=128)
    include_explanation: StrictBool = True

    @field_validator("text")
    @classmethod
    def usable_text(cls, value):
        if not value.strip():
            raise ValueError("Text must contain a non-whitespace character")
        if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
            raise ValueError("Text must contain valid Unicode code points")
        return value


class Score(Contract):
    value: Annotated[FiniteFloat, Field(ge=0, le=1)]
    type: Literal["calibrated_probability", "uncalibrated_probability"]
    label: Label = Field(alias="class")


class Occurrence(Contract):
    start: Nonnegative
    end: Nonnegative
    text: str

    @model_validator(mode="after")
    def ordered(self):
        if self.end <= self.start:
            raise ValueError("Span end must exceed start")
        return self


class Feature(Contract):
    feature: str
    tfidf_value: Annotated[FiniteFloat, Field(ge=0)]
    coefficient: FiniteFloat
    contribution: FiniteFloat
    supports_class: Label
    relation_to_prediction: Literal["supports", "opposes"]
    occurrences: list[Occurrence]
    occurrence_count: Nonnegative | None


class Highlight(Occurrence):
    feature: str
    contribution: FiniteFloat
    supports_class: Label
    contribution_scope: Literal["document_feature_total_not_per_occurrence"]


class ExplanationDetails(Contract):
    intercept: FiniteFloat
    active_feature_count: Nonnegative
    nonzero_contribution_count: Nonnegative
    all_feature_contribution_sum: FiniteFloat
    displayed_feature_contribution_sum: FiniteFloat
    omitted_feature_contribution_sum: FiniteFloat
    raw_decision_score: FiniteFloat
    reconstructed_raw_score: FiniteFloat
    reconstruction_absolute_error: Annotated[FiniteFloat, Field(ge=0)]
    raw_prediction: Label
    calibration_changed_prediction: bool
    sigmoid_a: FiniteFloat
    sigmoid_b: FiniteFloat
    calibrated_probability_fake: Annotated[FiniteFloat, Field(ge=0, le=1)]
    sigmoid_probability_absolute_error: Annotated[FiniteFloat, Field(ge=0)]
    text_truncated: Literal[False]
    learned_model_state_unchanged: Literal[True]


class Explanation(Contract):
    method: Literal["linear_local_contribution"]
    status: Literal["available", "no_matching_features", "no_nonzero_contributions"]
    reference_class: Literal["fake"]
    units: Literal["pre_calibration_log_odds"]
    sign_convention: str
    features: list[Feature]
    highlights: list[Highlight]
    offsets: str
    offset_mapping: str
    highlight_contribution_scope: str
    details: ExplanationDetails


class AnalyzeResponse(Contract):
    prediction: Label
    display_label: Literal["Likely reliable", "Potentially misleading"]
    score: Score
    model_version: str
    input_type: InputType
    evaluation_status: EvaluationStatus
    explanation_version: Literal["linear-local-v1"]
    explanation: Explanation | None
    recommendation: Literal["Further verification required"]
    warnings: list[str]

    @model_validator(mode="after")
    def consistent_prediction(self):
        if self.score.label != self.prediction:
            raise ValueError("Score class must match prediction")
        expected_display = {"real": "Likely reliable", "fake": "Potentially misleading"}[self.prediction]
        if self.display_label != expected_display:
            raise ValueError("Display label must match prediction")
        if self.input_type == "claim" and (self.evaluation_status != "experimental" or self.score.type != "uncalibrated_probability"):
            raise ValueError("Claim confidence must remain experimental/unvalidated")
        return self


class ErrorDetail(Contract):
    code: str
    message: str
    field: str | None = None


class ErrorResponse(Contract):
    error: ErrorDetail


class HealthResponse(Contract):
    status: Literal["ready"]
    model_version: str


class InputLimits(Contract):
    max_text_characters: int
    max_request_bytes: int


class InputCoverage(Contract):
    evaluation_status: EvaluationStatus
    score_type: Literal["calibrated_probability", "uncalibrated_probability"]
    calibration_validated: bool
    domain: str


class ModelInfo(Contract):
    id: str
    version: str
    aliases: list[str]
    accepted_input_types: list[InputType]
    evaluated_input_types: list[InputType]
    label_mapping: dict[Label, int]
    display_labels: dict[Label, str]
    input_coverage: dict[InputType, InputCoverage]
    input_limits: InputLimits
    explanation_method: Literal["linear_local_contribution"]
    explanation_version: Literal["linear-local-v1"]
    dataset_version: str
    test_evaluation_version: str
    recommendation: Literal["Further verification required"]


class ModelsResponse(Contract):
    default_model: str
    models: list[ModelInfo]
