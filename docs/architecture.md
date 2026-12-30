# NewsLens architecture

The current implementation is a repository-local research pipeline and a
FastAPI inference service with a React web client. The browser extension is
deferred. See [the project plan](../PROJECT_PLAN.md),
[frontend design](../FRONTEND_DESIGN.md), and [API contract](api.md).

```mermaid
flowchart LR
    D[Ignored ISOT data] --> R[Research scripts and configs]
    R --> A[Frozen model artifacts and manifests]
    R --> P[Versioned reports and figures]
    A --> E[Research explanation engine]
    E --> S[Backend explanation adapter]
    S --> I[Inference service]
    I --> H[Shared HTTP routes]
    H --> W[NewsLens web client]
    H --> X[Planned browser extension]
```

## Code boundaries

- `data/raw/isot/` contains downloaded CSVs; `data/processed/isot-article-v1/`
  contains generated records and grouped splits. Both are Git-ignored.
- `research/` owns reproducible preparation, fitting, calibration, evaluation
  and signed TF-IDF feature calculations. `research/configs/` pins policies
  and artifact checksums. `notebooks/` is reserved for exploratory work.
  The [BERT Mini comparison](bert-comparison.md) uses a separate offline CLI
  and model artifact.
- `artifacts/` holds versioned dataset/model/evaluation metadata. The three frozen ISOT v1 model files are tracked alongside their manifests
  and split assignments. Other generated model files are ignored.
- `reports/metrics/`, `reports/figures/` and the specialised audit/explanation/
  backend folders hold evidence. Historical figure paths remain intact;
  [the figure index](../reports/figures/README.md) explains the copies.
- `backend/app/main.py` creates the app, middleware, error handlers, lifespan
  and configured OpenAPI. `routes.py` defines the three shared HTTP endpoints.
- `backend/app/services/inference.py` owns readiness, catalogue, request
  orchestration, response validation and the single active worker slot.
  `services/explanation.py` loads the existing research engine without
  duplicating feature calculations. `schemas.py` defines transport types;
  `config.py`, `errors.py` and `middleware.py` support the HTTP boundary.
- `backend/pyproject.toml` declares runtime/dev dependencies. It installs a
  dependency-only distribution; launch the source from the repository root,
  where research configs and frozen artifacts are available. Requirements
  files remain compatible pinned installation alternatives.
- [frontend/apps/web](../frontend/README.md) owns React Router, the in-memory
  draft and report, accessible text rendering and the static research pages.
  Vite selects only aggregate metrics from the frozen test report at build time.
  The extension route is informational.
- `frontend/packages/api-client` owns Zod contracts, inferred TypeScript types,
  request limits, transport and errors. The browser obtains the model catalogue
  before submitting text. Only the backend performs inference.

## Request lifecycle

At startup, load the checksum-pinned frozen model once. The loading adapter
blocks raw/processed dataset reads. Failed loading leaves readiness unavailable;
it never triggers automatic training. Routes obtain the service from app state.

Analysis validates the exact submitted text and explicit input type, then runs
the frozen explanation engine off the event loop. Only one inference is active
per process. Results retain the model version, predicted class probability,
signed local contributions, verified original-text offsets, limitations and
fixed verification recommendation. Omitting explanations only changes response
presentation. Articles have historical ISOT evaluation/calibration coverage;
claims are accepted but remain experimental and unvalidated.

Configured body/text limits, exact-origin CORS and per-peer rate limits bound
requests. A timeout cannot kill the Python worker; it retains the slot until
completion. Run one worker with proxy headers and access logs disabled for the
documented direct-local setup. No article history, database, remote
fact-checking service, URL extraction or automatic retraining is implemented.
Public deployment capacity has not been benchmarked.

## Verification boundaries

Backend unit and route tests use controlled fixtures. The separate
`backend/verify_api.py` checks actual local HTTP responses against direct
production-artifact inference using synthetic text, then stops its server.
Research tests use small synthetic inputs. None of these checks reopens the
frozen test dataset or measures new model accuracy. See
[backend verification](../reports/backend/README.md) for commands and evidence.
