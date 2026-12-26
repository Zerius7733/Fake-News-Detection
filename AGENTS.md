# Repository instructions for coding agents

These instructions apply throughout this repository. Follow the user's current
request first, then these instructions and the project documents. They do not
introduce an additional approval gate for routine authorised work.

## Read before changing code

Read `PROJECT_PLAN.md` and inspect existing code before implementing a milestone.
For client work, also read `FRONTEND_DESIGN.md`. Consult `docs/architecture.md`,
`docs/api.md` and `docs/openapi.json` for current implementation boundaries and
the concrete API contract. Plans describe future scope as well as completed
work: do not claim an unimplemented feature exists. Report conflicts explicitly
and resolve them within the user's authorised scope; do not silently rewrite
the plan to justify a different architecture.

## Follow the planned structure

- Root: project documents, this file, `.gitignore` and `.env.example`.
- `data/raw/` and `data/processed/`: ignored datasets and generated splits.
  Document provenance and access in `data/README.md`.
- `notebooks/`: exploration only. Put repeatable work in `research/`, policies
  in `research/configs/`, and isolated research tests in `research/tests/unit/`.
- `artifacts/`: versioned manifests, checksums and split membership. Track the
  three frozen ISOT v1 model files explicitly allowed by `.gitignore`. Keep
  other generated model weights ignored. `reports/metrics/` holds metrics, `reports/figures/` figures,
  and `reports/experiments.md` the experiment index. Specialised audit,
  explanation and backend report folders may coexist with these.
- `backend/app/main.py`: application assembly/lifecycle. `routes.py`: HTTP
  routes. `schemas.py`: typed contracts. `services/inference.py`: orchestration.
  `services/explanation.py`: adapter to `research/explain.py`; do not copy the
  explanation algorithm. Supporting configuration/errors/middleware stay in
  `backend/app/`. Declare backend dependencies in `backend/pyproject.toml` and
  keep compatibility requirements files consistent.
- `backend/tests/unit/`: service/configuration tests.
  `backend/tests/integration/`: HTTP contract tests. Keep production-artifact
  smoke checks separate from fixtures.
- `frontend/`: follow the frontend design's `apps/web`, eventual
  `apps/extension` and useful shared packages. Do not scaffold empty packages
  or implement optional transformers/extension features merely to fill a tree.
- `docs/`: architecture, API, dataset/model cards and explanation semantics.

Use the planned paths for new implementation. Preserve frozen historical files
whose paths/checksums are recorded; document necessary compatibility copies or
exceptions rather than rewriting provenance. Do not reorganise coursework,
submission output or unrelated user files as part of application changes.

## Preserve research integrity and product semantics

The selected model and final test evaluation are frozen. Do not retrain, tune,
recalibrate, change thresholds, rebuild splits or reuse observed test results
as part of routine backend/frontend work. A specifically requested new
experiment needs its own versioned configuration, provenance and evaluation.
Routine API checks use synthetic text and must not reopen raw/processed data.
Never fabricate predictions, metrics, datasets or feature explanations.

Preserve `real` / `fake` mapping to "Likely reliable" / "Potentially misleading",
the typed class probability, faithful textual contributions and
`Further verification required` for both classes. Articles are the primary
evaluated input; short claims remain visibly experimental until separately
evaluated. Predictions and influential words are not factual verification.
Keep both clients on the same typed HTTP contract; update schema, OpenAPI,
documentation and relevant fixtures together for deliberate API changes.

Keep original text/verified Unicode offsets consistent. Render text safely.
Do not log article bodies, retain history, add analytics or expose secrets.
Keep raw data, generated splits, other model weights, caches and local
`.env` files ignored; keep `.env.example` free of secrets. Do not weaken artifact checks,
request limits, error sanitisation or CORS merely to make a test pass.

## Verify and report

Run checks appropriate to changed code from the repository root:

```powershell
python -m unittest discover -s backend/tests -v
python -m unittest discover -s research/tests/unit -v
python backend/verify_api.py
git diff --check
```

Backend requirements include HTTP test dependencies with the `dev` extra;
research/calibration requirements are documented in the README. The smoke
check requires existing ignored artifacts and local sockets; it starts and
stops its own loopback server. It must not train or access dataset files.
Run backend checks after backend refactors, research checks after research
changes, and the production smoke check when inference wiring/HTTP integration
changes. For client changes use the actual frontend scripts once implemented.
Do not invent passing checks or rerun experiments for cosmetic changes.

Finish each milestone with changed behaviour/paths, verification results,
material blockers and the next step. Keep setup, architecture and API docs
aligned. Work sequentially in this checkout unless concurrent work is requested;
use the plan's branch/worktree ownership guidance if it is requested.
