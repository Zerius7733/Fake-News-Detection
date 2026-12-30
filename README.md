# Fake-News-Detection

Explainable NLP classification of English-language news text. Accept short claims and complete articles through one shared API and web interface, with complete articles as the primary research target. Evaluate the two input types separately and mark unevaluated uses experimental. Model predictions do not independently verify facts.

Dataset audit, reproducible grouped preparation, majority/TF-IDF + logistic regression baselines, sigmoid calibration, a frozen final test comparison, local textual explanations and the FastAPI backend are implemented. The prepared article dataset contains 38,274 bodies. The calibrated artifact achieved test accuracy 99.16%, macro F1 0.9915 and Brier score 0.006260; no tuning used test results.

The [NewsLens web app](frontend/README.md) connects to the local FastAPI service. Start the [backend](backend/README.md), then run `pnpm install --frozen-lockfile` and `pnpm dev` from `frontend/`. Open [NewsLens](http://localhost:5173). The extension remains deferred.

- [Project plan](PROJECT_PLAN.md): scope, datasets, shared API contract, evaluation, development sequence and worktree guidance.
- [Frontend design](FRONTEND_DESIGN.md): web/extension layouts, shared components and integration requirements.
- [Architecture](docs/architecture.md): implemented code boundaries, inference lifecycle and web client.
- [Agent instructions](AGENTS.md): repository structure, plan adherence and verification rules for coding sessions.

The core result shows “Likely reliable” / “Potentially misleading”, correctly labelled model confidence, actual textual features influencing the prediction, and the fixed recommendation “Further verification required”.

Start with dataset feasibility and a documented binary label mapping, then reproducible preparation and majority/TF-IDF + logistic regression baselines. Include calibration assessment and linear feature contributions in the core. Agree the API contract before concurrent backend/frontend work and integrate the real four-part result. Transformers are optional comparisons unless academically required; the browser extension is secondary.

Dataset setup: follow [data/README.md](data/README.md) to obtain the exact raw snapshot. Preparation uses Python 3.11+ and the standard library:

```powershell
python research/prepare_data.py --rescan-near-duplicates
```

The command writes ignored article text under `data/processed/isot-article-v1/` and tracked ID-only manifests, checksums and verification under `artifacts/datasets/isot-article-v1/`. It uses the reviewed exclusions, seed 42, and grouped/class-stratified 70/10/10/10 train/validation/calibration/test assignments. The optional full lexical rescan takes more time/memory than cached-edge checks. Verify saved files with `python research/prepare_data.py --verify-only --rescan-near-duplicates`.

See the [preparation and leakage report](reports/dataset_audit/isot_preparation.md) and [dataset card](docs/dataset-card.md). All recorded lexical-duplicate checks passed; this does not establish publisher-independent or semantic-duplicate-free evaluation.

Baseline training and the full test suite also require the dependencies in `research/requirements.txt`; the recorded run used Python 3.14.2:

```powershell
python -m pip install -r research/requirements.txt
python -m unittest discover -s research/tests/unit -v
python research/train_baseline.py
```

Training opens only train/validation, blocks calibration/test file access, and saves the fitted vectoriser/classifier together under `artifacts/models/isot-tfidf-lr-v1/`. See the [validation comparison](reports/metrics/isot-baselines-v1/comparison.md) and [model card](docs/model-card.md). Those baseline probabilities remain uncalibrated; validation results are not final test or real-world fact-checking performance.

For sigmoid calibration and its confidence checks:

```powershell
python -m pip install -r research/requirements-calibration.txt
python research/calibrate.py
```

This stage opens only calibration articles, checks grouped five-fold OOF probabilities, then fits the saved sigmoid on all calibration data without refitting the base classifier. Its audit guard blocks train/validation/test dataset opens. The new artifact is under `artifacts/models/isot-tfidf-lr-sigmoid-v1/`; original models are preserved. See the [before/after confidence assessment](reports/metrics/isot-calibration-v1/comparison.md). The subsequent independent test comparison is recorded separately; confidence validity outside the assessed article domain remains unestablished.

The frozen final comparison can be reproduced with `python research/evaluate.py`. It opens only test articles, blocks fitting methods and preserves all three model artifacts/decision rules. See the [test comparison](reports/metrics/isot-test-v1/comparison.md) and [evaluation manifest](artifacts/evaluations/isot-test-v1/manifest.json). Uncalibrated LR has slightly higher accuracy (99.19% versus 99.16%); sigmoid has better aggregate probability metrics but more high-confidence errors. These results were reported without a test-driven model/threshold change.

Explain a fresh input with the frozen calibrated model:

```powershell
python research/explain.py --text "The committee published its report after reviewing the available evidence. Officials said further research is needed."
```

The adapter returns the prediction/score, supporting and opposing words/phrases, verified original-text spans where available, and the verification recommendation. Contributions exactly reconstruct the underlying linear score with the intercept and omitted terms; they are not percentages of calibrated confidence or factual evidence. No model or dataset is changed. See [explanation semantics and API integration](docs/explanations.md).

The optional [BERT Mini article comparison](docs/bert-comparison.md) runs locally from the command line alongside the frozen TF-IDF model.

A clone includes the three frozen ISOT v1 models and their manifests. The API uses the bundled TF-IDF pipeline and calibrated model, so local serving requires only the backend dependencies.

Run the shared API from the repository root:

```powershell
python -m pip install "./backend[dev]"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
```

The service loads the frozen adapter once and exposes `/health`, `/v1/models`, `/v1/analyze`, plus `/docs` and `/openapi.json`. See [backend setup](backend/README.md), [the API contract](docs/api.md) and [OpenAPI snapshot](docs/openapi.json). It validates inputs, returns structured errors, preserves article/claim limitations, and applies configured CORS, body/character limits, a per-client quota and one-at-a-time inference with safe timeout recovery. It writes no article history and performs no model fitting/tuning.

Run `python -m unittest discover -s backend/tests -v` for the 18 offline checks. `python backend/verify_api.py` runs a temporary local HTTP server with production artifacts, compares responses with direct inference, exports OpenAPI and stops the server. [Verification](reports/backend/api_smoke.json) passed without reopening dataset files or changing model artifacts.
