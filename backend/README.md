# NewsLens FastAPI backend

Run from the **repository root** with the checksum-matching frozen models included in the repository. The recorded environment is Python 3.14.2; the pinned NumPy dependency requires Python 3.12+. Dependencies are declared in `backend/pyproject.toml`. The dependency-only distribution is installed below; run application source from the repository root so the research configuration and frozen artifacts remain available.

```powershell
python -m pip install "./backend[dev]"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
```

Use `python -m pip install ./backend` if only serving, without HTTP test dependencies. The pinned `backend/requirements.txt` and `backend/requirements-dev.txt` remain compatible alternatives and must match the project metadata. No training, dataset loading, downloads or model tuning occur at startup or during requests. The default loader blocks raw/processed dataset reads and verifies the model/provenance checksums. Missing/incompatible artifacts leave readiness unavailable (503); correct setup and restart rather than retraining automatically.

After startup:

- [Health](http://127.0.0.1:8000/health)
- [Model catalogue](http://127.0.0.1:8000/v1/models)
- [Interactive API documentation](http://127.0.0.1:8000/docs)
- [Live OpenAPI](http://127.0.0.1:8000/openapi.json)

See [the architecture](../docs/architecture.md), [the API contract](../docs/api.md) and [exported OpenAPI](../docs/openapi.json). The export was obtained from a real temporary server, not a separate hand-written schema.

Example PowerShell request:

```powershell
$analysisRequest = @{
    text = "The committee published its report after reviewing the available evidence. Officials said further research is needed."
    input_type = "article"
    model = "default"
    include_explanation = $true
} | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/v1/analyze" -Method Post -ContentType "application/json" -Body $analysisRequest
```

## Configuration

Defaults are 100,000 Unicode code points per text, 1 MiB per HTTP request body, a 30-second inference response timeout, and 60 analysis attempts per minute per client. These are operational caps, not scientific minimums or model context windows. Input is rejected rather than silently truncated. One analysis runs at a time per process; extra requests receive 503 `service_busy` rather than joining an unbounded queue.

See [.env.example](../.env.example) for the supported `NEWSLENS_*` settings. The application reads shell environment variables and **does not automatically load `.env`**. For example:

```powershell
$env:NEWSLENS_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
$env:NEWSLENS_INFERENCE_TIMEOUT_SECONDS = "30"
```

CORS permits exact configured origins, GET/POST, and the Content-Type header; credentials and wildcard origins are disabled. The default origins match the proposed Vite web client. The rate limiter uses the ASGI client address, keeps a bounded in-memory process-local sliding window, and ignores HTTP forwarding headers itself. Keep `--no-proxy-headers` for this direct local launch so Uvicorn also ignores spoofed forwarding headers. Health and model discovery are not rate limited. Use one worker: every additional process would load its own model and have its own capacity/quota.

Inference is moved off the event loop. A timeout returns 504 but cannot kill a running Python inference thread; the slot remains occupied until it truly finishes. A retry during that period receives `service_busy`. Shutdown waits for active inference. The supplied launcher disables access logs; application failures log exception types only, without text, request bodies, exception messages or stack traces. Text is transient while the request/worker runs; the application writes no article history or prediction logs.

## Checks

These checks use synthetic fixtures and no downloaded model weights or datasets:

```powershell
python -m unittest discover -s backend/tests -v
```

They include HTTP route/status/schema checks in `tests/integration/` and configuration, rate-window and concurrency/timeout checks in `tests/unit/`. Eighteen tests passed.

To compare real production-artifact HTTP responses with direct inference:

```powershell
python backend/verify_api.py
```

This needs the existing ignored model artifacts and permission for local loopback sockets. It starts a hidden, temporary localhost Uvicorn process on an ephemeral port, checks article/claim parity, readiness, catalogue/aliases, explanation omission, validation/limits, CORS and rate enforcement, then stops its own server. It opens no raw/processed dataset files. Outputs are [the smoke-test record](../reports/backend/api_smoke.json) and the OpenAPI export. The smoke process uses a 10-request/minute quota to exercise rate limits quickly; the normal service default remains 60.

Windows Python's event loop itself creates local sockets. Agent sandbox restrictions blocked that setup during initial verification; running the local tests with loopback permissions enabled passed. No external network services were called. The checks do not require a GPU, browser extension, database, accounts or a frontend server.
