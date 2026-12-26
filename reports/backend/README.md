# Backend verification

Implemented `GET /health`, `GET /v1/models` and `POST /v1/analyze` with startup-only loading of the frozen explanation adapter. The service has typed request/result/catalogue/error contracts, strict input validation, bounded bodies/text, one outstanding inference, timeout/busy handling, exact-origin CORS and an in-memory sliding-window quota. No training, tuning, article history or corpus reads were added.

## Offline checks

Eighteen backend tests passed:

```powershell
python -m unittest discover -s backend/tests -v
```

The tests use controlled fixtures rather than model weights/data. They cover readiness/startup failure, original-text preservation, article/claim score semantics, explicit/default model alias, explanation omission, OpenAPI aliases/effective limits, strict/malformed/extra input, Unicode, invalid model output/spans, safe error/log messages, exact CORS, chunked/oversized bodies, rate-window boundaries, concurrent requests, and timeout recovery while the worker keeps its slot.

Windows event-loop construction requires loopback sockets even for an in-memory ASGI TestClient. These tests initially stalled inside the sandbox's socket setup, before app startup; rerunning with local socket permissions passed. Both stalled test processes were stopped. No external services were accessed.

## Production-artifact HTTP checks

[api_smoke.json](api_smoke.json) records a real Uvicorn server started on an ephemeral loopback port and stopped after verification. Article and claim result JSON matched direct inference from the frozen production adapter exactly. Explicit model alias, explanation omission, health/catalogue, character validation/limits, CORS preflight and rate enforcement against spoofed forwarding headers also passed. The smoke server used 10 attempts/minute to exercise rate limits; normal configuration remains 60.

The [OpenAPI snapshot](../../docs/openapi.json) was retrieved from that running server. All pinned model/provenance checksums remain unchanged. Input cases were authored synthetic text, with no raw/processed dataset reads or new model-performance claims.

```powershell
python backend/verify_api.py
```

The smoke helper needs existing local ignored artifacts and local socket permissions. It saves only the aggregate check record and OpenAPI export, and cleans up its owned temporary server/log directory. The normal backend is not left running by verification; start it using [the documented command](../../backend/README.md).

## Planned structure alignment

The backend now separates application assembly (`app/main.py`), routes
(`app/routes.py`), inference orchestration (`app/services/inference.py`) and
frozen-engine loading (`app/services/explanation.py`). The research explanation
algorithm remains shared rather than copied. Dependencies are declared in
`backend/pyproject.toml`; requirements files remain compatible alternatives.
All 18 backend tests and the production HTTP smoke check passed after this
refactor. An offline pip dry run accepted the project metadata and resolved
the existing pinned runtime/dev dependencies without downloading packages.
