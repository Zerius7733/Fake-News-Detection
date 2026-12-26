import unittest

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.services.inference import MODEL_VERSION
from backend.tests.support import StubEngine


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = StubEngine()
        self.client = TestClient(create_app(Settings(), lambda: self.engine))
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)

    def post(self, **updates):
        return self.client.post("/v1/analyze", json={"text": "hello", "input_type": "article", **updates})

    def test_health_models_and_openapi_contract(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ready", "model_version": MODEL_VERSION})
        model = self.client.get("/v1/models").json()["models"][0]
        self.assertEqual(model["accepted_input_types"], ["article", "claim"])
        self.assertEqual(model["evaluated_input_types"], ["article"])
        self.assertFalse(model["input_coverage"]["claim"]["calibration_validated"])
        schema = self.client.get("/openapi.json").json()
        response_schema = schema["paths"]["/v1/analyze"]["post"]["responses"]
        self.assertIn("504", response_schema)
        self.assertIn("AnalyzeResponse", schema["components"]["schemas"])
        self.assertIn("class", schema["components"]["schemas"]["Score"]["properties"])
        self.assertEqual(schema["components"]["schemas"]["AnalyzeRequest"]["properties"]["text"]["maxLength"], 100000)

    def test_article_claim_alias_and_optional_explanation(self):
        for kind in ["article", "claim"]:
            response = self.post(input_type=kind, model=MODEL_VERSION)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["input_type"], kind)
            self.assertEqual(response.json()["score"]["class"], "fake")
            self.assertEqual(response.json()["recommendation"], "Further verification required")
        response = self.post(include_explanation=False)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["explanation"])

    def test_original_text_preserved(self):
        text = "  ðŸ˜€ hello\nworld  "
        self.assertEqual(self.post(text=text).status_code, 200)
        self.assertEqual(self.engine.calls[-1][0], text)

    def test_strict_validation_unknown_models_and_safe_errors(self):
        for updates, field in [({"text": " \n\t"}, "text"), ({"text": 4}, "text"),
                               ({"text": {"PRIVATE_ARTICLE": "secret"}}, "text"),
                               ({"input_type": "url"}, "input_type"), ({"include_explanation": "false"}, "include_explanation"),
                               ({"model": "unknown"}, "model")]:
            with self.subTest(updates=updates):
                response = self.post(**updates)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["field"], field)
                self.assertNotIn("PRIVATE_ARTICLE", response.text)
        self.assertEqual(self.post(extra="PRIVATE_ARTICLE").status_code, 422)
        self.assertEqual(len(self.engine.calls), 0)

    def test_missing_type_and_invalid_unicode_are_rejected(self):
        self.assertEqual(self.client.post("/v1/analyze", json={"text": "hello"}).status_code, 422)
        invalid = b'{"text":"\\ud800","input_type":"article"}'
        response = self.client.post("/v1/analyze", content=invalid, headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(len(self.engine.calls), 0)

    def test_json_content_type_invalid_json_and_http_errors(self):
        response = self.client.post("/v1/analyze", content=b'{"text":', headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "invalid_json")
        self.assertEqual(self.client.post("/v1/analyze", content="hello").status_code, 415)
        self.assertEqual(self.client.get("/v1/analyze").json()["error"]["code"], "method_not_allowed")
        self.assertEqual(self.client.get("/unknown").json()["error"]["code"], "not_found")

    def test_cors_preflight_and_errors(self):
        allowed = "http://localhost:5173"
        response = self.client.options("/v1/analyze", headers={"Origin": allowed, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["access-control-allow-origin"], allowed)
        self.assertNotIn("access-control-allow-credentials", response.headers)
        bad = self.client.options("/v1/analyze", headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "POST"})
        self.assertNotIn("access-control-allow-origin", bad.headers)
        error = self.client.post("/v1/analyze", json={"text": "", "input_type": "article"}, headers={"Origin": allowed})
        self.assertEqual(error.headers["access-control-allow-origin"], allowed)


class BoundaryAndFailureTests(unittest.TestCase):
    def test_character_limit_and_body_limit_without_content_length(self):
        engine = StubEngine()
        with TestClient(create_app(Settings(max_text_characters=16, max_request_bytes=1024), lambda: engine)) as client:
            self.assertEqual(client.post("/v1/analyze", json={"text": "x" * 16, "input_type": "article"}).status_code, 200)
            oversized = client.post("/v1/analyze", json={"text": "x" * 17, "input_type": "article"})
            self.assertEqual(oversized.status_code, 413)
            self.assertEqual(oversized.json()["error"]["field"], "text")
            chunks = iter([b'{"text":"', b"x" * 1100, b'","input_type":"article"}'])
            response = client.post("/v1/analyze", content=chunks, headers={"Content-Type": "application/json", "Origin": "http://localhost:5173"})
            self.assertEqual(response.status_code, 413)
            self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:5173")
            self.assertEqual(len(engine.calls), 1)

    def test_rate_limit_ignores_untrusted_forwarded_headers(self):
        with TestClient(create_app(Settings(rate_limit_per_minute=1), StubEngine)) as client:
            data = {"text": "hello", "input_type": "article"}
            self.assertEqual(client.post("/v1/analyze", json=data, headers={"X-Forwarded-For": "one"}).status_code, 200)
            response = client.post("/v1/analyze", json=data, headers={"X-Forwarded-For": "two"})
            self.assertEqual(response.status_code, 429)
            self.assertIn("retry-after", response.headers)
            self.assertEqual(client.get("/health").status_code, 200)

    def test_failed_startup_is_not_ready_and_does_not_leak_details(self):
        def broken():
            raise FileNotFoundError("PRIVATE_ARTIFACT_PATH")

        with self.assertLogs("newslens.api", level="ERROR") as logs:
            with TestClient(create_app(Settings(), broken)) as client:
                for path in ["/health", "/v1/models"]:
                    response = client.get(path)
                    self.assertEqual(response.status_code, 503)
                    self.assertNotIn("PRIVATE_ARTIFACT_PATH", response.text)
                self.assertEqual(client.post("/v1/analyze", json={"text": "hello", "input_type": "article"}).status_code, 503)
        self.assertNotIn("PRIVATE_ARTIFACT_PATH", "".join(logs.output))

    def test_failed_inference_fails_closed_without_body_or_stack_trace(self):
        class Broken(StubEngine):
            def analyze(self, *args, **kwargs):
                raise RuntimeError("PRIVATE_ARTICLE_BODY")

        with self.assertLogs("newslens.api", level="ERROR") as logs:
            with TestClient(create_app(Settings(), Broken)) as client:
                response = client.post("/v1/analyze", json={"text": "PRIVATE_ARTICLE_BODY", "input_type": "article"})
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("PRIVATE_ARTICLE_BODY", response.text)
                self.assertNotIn("Traceback", response.text)
                self.assertEqual(client.get("/health").status_code, 503)
        self.assertNotIn("PRIVATE_ARTICLE_BODY", "".join(logs.output))

    def test_malformed_engine_response_is_not_a_success(self):
        class Invalid(StubEngine):
            def analyze(self, *args, **kwargs):
                payload = super().analyze(*args, **kwargs)
                payload["score"]["value"] = float("nan")
                return payload

        with self.assertLogs("newslens.api", level="ERROR"):
            with TestClient(create_app(Settings(), Invalid)) as client:
                self.assertEqual(client.post("/v1/analyze", json={"text": "hello", "input_type": "article"}).status_code, 503)

    def test_invalid_span_cannot_escape_as_a_success(self):
        class InvalidSpan(StubEngine):
            def analyze(self, *args, **kwargs):
                payload = super().analyze(*args, **kwargs)
                payload["explanation"]["highlights"] = [{"start": 0, "end": 9999, "text": "not the input",
                    "feature": "input", "contribution": 1., "supports_class": "fake",
                    "contribution_scope": "document_feature_total_not_per_occurrence"}]
                return payload

        with self.assertLogs("newslens.api", level="ERROR"):
            with TestClient(create_app(Settings(), InvalidSpan)) as client:
                self.assertEqual(client.post("/v1/analyze", json={"text": "hello", "input_type": "article"}).status_code, 503)
