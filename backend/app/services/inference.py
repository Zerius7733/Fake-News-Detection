"""One startup-loaded adapter and one outstanding inference task per process."""

import asyncio
import logging
from contextlib import suppress

from .explanation import DISPLAY, EXPLANATION_VERSION, load_explainer

from ..errors import APIError
from ..schemas import AnalyzeResponse, ModelsResponse


MODEL_VERSION = "isot-tfidf-lr-sigmoid-v1"
LOGGER = logging.getLogger("newslens.api")


class InferenceService:
    def __init__(self, settings, engine_factory=None):
        self.settings = settings
        def default_factory():
            return load_explainer(settings)

        self._factory = engine_factory or default_factory
        self._engine = None
        self._ready = False
        self._task = None

    @property
    def ready(self):
        return self._ready and self._engine is not None

    async def start(self):
        try:
            engine = await asyncio.to_thread(self._factory)
            if engine.model_version != MODEL_VERSION:
                raise ValueError("Unsupported model version")
            self._engine, self._ready = engine, True
        except Exception as exc:
            self._ready = False
            LOGGER.error("Frozen inference startup unavailable (%s)", type(exc).__name__)

    def require_ready(self):
        if not self.ready:
            raise APIError("model_unavailable", "Frozen inference resources are unavailable; restart after correcting setup.", 503)

    def catalogue(self):
        self.require_ready()
        return ModelsResponse.model_validate({"default_model": MODEL_VERSION, "models": [{
            "id": MODEL_VERSION, "version": MODEL_VERSION, "aliases": ["default"],
            "accepted_input_types": ["article", "claim"], "evaluated_input_types": ["article"],
            "label_mapping": {"real": 0, "fake": 1}, "display_labels": DISPLAY,
            "input_coverage": {
                "article": {"evaluation_status": "evaluated", "score_type": "calibrated_probability",
                            "calibration_validated": True, "domain": "ISOT historical article setting; unfamiliar sources may differ"},
                "claim": {"evaluation_status": "experimental", "score_type": "uncalibrated_probability",
                          "calibration_validated": False, "domain": "Article-fitted mapping applied; claims have not been evaluated"}},
            "input_limits": {"max_text_characters": self.settings.max_text_characters,
                             "max_request_bytes": self.settings.max_request_bytes},
            "explanation_method": "linear_local_contribution", "explanation_version": EXPLANATION_VERSION,
            "dataset_version": "isot-article-v1", "test_evaluation_version": "isot-test-v1",
            "recommendation": "Further verification required"}]})

    def _predict(self, payload):
        try:
            response = AnalyzeResponse.model_validate(self._engine.analyze(payload.text, input_type=payload.input_type, top_k=5))
            if response.model_version != MODEL_VERSION or response.input_type != payload.input_type:
                raise ValueError("Inference response context mismatch")
            if response.explanation is not None:
                for feature in response.explanation.features:
                    for span in feature.occurrences:
                        if span.end > len(payload.text) or payload.text[span.start:span.end] != span.text:
                            raise ValueError("Invalid original-text feature offsets")
                last_end = 0
                for span in response.explanation.highlights:
                    if span.start < last_end or span.end > len(payload.text) or payload.text[span.start:span.end] != span.text:
                        raise ValueError("Invalid original-text highlights")
                    last_end = span.end
            if not payload.include_explanation:
                response = response.model_copy(update={"explanation": None})
            return response
        except Exception as exc:
            # Messages/tracebacks may include input; log only the exception type.
            self._ready = False
            LOGGER.error("Frozen inference unavailable (%s)", type(exc).__name__)
            raise APIError("model_unavailable", "Frozen inference could not produce a valid result; restart after correcting setup.", 503) from None

    def _finished(self, task):
        if self._task is task:
            self._task = None
        if not task.cancelled():
            task.exception()  # Consume exceptions even after a request times out/disconnects.

    async def analyze(self, payload):
        self.require_ready()
        if payload.model not in ("default", MODEL_VERSION):
            raise APIError("unknown_model", "The requested model is not available.", 422, "model")
        if len(payload.text) > self.settings.max_text_characters:
            raise APIError("text_too_long", "Text exceeds the configured character limit.", 413, "text")
        if self._task is not None and not self._task.done():
            raise APIError("service_busy", "An analysis is already running; retry shortly.", 503, headers={"Retry-After": "1"})
        task = asyncio.create_task(asyncio.to_thread(self._predict, payload))
        self._task = task
        task.add_done_callback(self._finished)
        try:
            # Shield keeps the slot occupied until the underlying thread actually finishes.
            return await asyncio.wait_for(asyncio.shield(task), timeout=self.settings.inference_timeout_seconds)
        except TimeoutError:
            raise APIError("inference_timeout", "Analysis exceeded the response timeout; retry after the current work finishes.", 504,
                           headers={"Retry-After": "1"}) from None

    async def close(self):
        if self._task is not None:
            with suppress(Exception):
                await asyncio.shield(self._task)
        self._engine, self._ready = None, False
