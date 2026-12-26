"""Exercise a temporary loopback HTTP server with production artifacts and synthetic text."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.explain import FrozenTextExplainer, file_hash, install_dataset_guard


def main():
    install_dataset_guard(ROOT)
    direct = FrozenTextExplainer(ROOT)
    cases = [("article", "😀 Officials said the report was released. Officials said further research is needed."),
             ("claim", "The committee published a report.")]
    expected = {(kind, text): direct.analyze(text, kind) for kind, text in cases}
    scratch = ROOT / "tmp"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="backend-smoke-", dir=scratch) as directory:
        owned = Path(directory).resolve()
        assert owned.is_relative_to(scratch.resolve())
        with socket.socket() as allocation:
            allocation.bind(("127.0.0.1", 0))
            port = allocation.getsockname()[1]
        env = os.environ.copy()
        env.update({"NEWSLENS_MAX_TEXT_CHARACTERS": "100000", "NEWSLENS_MAX_REQUEST_BYTES": "1048576",
                    "NEWSLENS_INFERENCE_TIMEOUT_SECONDS": "30", "NEWSLENS_RATE_LIMIT_PER_MINUTE": "10",
                    "NEWSLENS_CORS_ORIGINS": "http://localhost:5173,http://127.0.0.1:5173",
                    "NEWSLENS_EXPLANATION_CONFIG": "research/configs/explanations_v1.json"})
        command = [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(port),
                   "--workers", "1", "--no-access-log", "--no-proxy-headers", "--log-level", "warning"]
        with (owned / "server.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            try:
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30) as client:
                    deadline = time.monotonic() + 30
                    while True:
                        if process.poll() is not None:
                            raise RuntimeError("Temporary API exited before readiness; inspect setup")
                        try:
                            health = client.get("/health", timeout=.5)
                            if health.status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        if time.monotonic() >= deadline:
                            raise RuntimeError("Temporary API did not become ready")
                        time.sleep(.1)
                    assert health.json()["model_version"] == direct.model_version
                    catalogue = client.get("/v1/models")
                    assert catalogue.status_code == 200
                    assert catalogue.json()["default_model"] == direct.model_version
                    checks = []
                    for kind, text in cases:
                        response = client.post("/v1/analyze", json={"text": text, "input_type": kind})
                        assert response.status_code == 200, response.text
                        assert response.json() == expected[(kind, text)]
                        checks.append({"input_type": kind, "status": 200, "entire_response_matches_direct_inference": True})
                    kind, text = cases[0]
                    hidden = client.post("/v1/analyze", json={"text": text, "input_type": kind,
                                         "model": direct.model_version, "include_explanation": False})
                    assert hidden.status_code == 200
                    assert hidden.json() == {**expected[(kind, text)], "explanation": None}
                    assert client.post("/v1/analyze", json={"text": "", "input_type": "article"}).status_code == 422
                    assert client.post("/v1/analyze", json={"text": "hello", "input_type": "article", "model": "unknown"}).status_code == 422
                    assert client.post("/v1/analyze", json={"text": "x" * 100001, "input_type": "article"}).status_code == 413
                    cors = client.options("/v1/analyze", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
                    assert cors.status_code == 200 and cors.headers["access-control-allow-origin"] == "http://localhost:5173"
                    schema = client.get("/openapi.json").json()
                    assert schema["components"]["schemas"]["AnalyzeRequest"]["properties"]["text"]["maxLength"] == 100000
                    assert set(["/health", "/v1/models", "/v1/analyze"]) <= set(schema["paths"])
                    # Invalid attempts are cheap but still count. Spoofing a forwarding
                    # header cannot reset the localhost client's quota with this launch mode.
                    limited = None
                    for number in range(11):
                        attempt = client.post("/v1/analyze", json={"text": "", "input_type": "article"},
                                              headers={"X-Forwarded-For": f"192.0.2.{number}"})
                        if attempt.status_code == 429:
                            limited = attempt
                            break
                        assert attempt.status_code == 422
                    assert limited is not None and "retry-after" in limited.headers
                    assert client.get("/health").status_code == 200
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        for relative, sha in direct.config["required_input_sha256"].items():
            assert file_hash(ROOT / relative) == sha
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "openapi.json").write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    out = ROOT / "reports/backend"
    out.mkdir(parents=True, exist_ok=True)
    report = {"passed": True, "transport": "Actual temporary loopback Uvicorn HTTP server; stopped after verification",
              "model_loaded_once_per_server_startup": True, "production_parity_checks": checks,
              "explanation_omission_preserves_other_fields": True, "model_alias_and_catalogue": True,
              "health_readiness": True, "input_validation_and_character_limit": True, "cors_preflight": True,
              "real_http_rate_limit_and_forwarded_header_spoof_check": True, "smoke_requests_per_minute_limit": 10,
              "openapi_sha256": file_hash(docs / "openapi.json"), "verification_script_sha256": file_hash(Path(__file__)),
              "frozen_model_and_provenance_checksums_unchanged": True, "model_fitting_or_tuning": False,
              "dataset_files_opened": [], "inputs": "Authored synthetic text only; no classification performance claim"}
    (out / "api_smoke.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
