# Fake News Detection with NLP --- Project Blueprint

## 1. Project overview

Develop and evaluate an explainable NLP-based system that flags potentially misleading English-language news content. Demonstrate it through a standalone web application and a complementary browser extension. Both interfaces use the same backend and trained models. This is a decision-support research prototype, not an automated fact-checker or a production service.

This blueprint extends the existing FYP project plan. Technology choices, API contracts and milestones below are proposed implementation decisions, not previously approved academic requirements.

## 2. Objectives and scope

-   Review existing fake news detection research and publicly available datasets.
-   Establish traditional machine-learning baselines and compare them with contextual transformer models.
-   Evaluate predictive performance, confidence calibration and generalisation to unfamiliar content.
-   Explain which textual features influence predictions, without presenting them as verified evidence.
-   Build a web application for detailed analysis and a browser extension for convenient in-page analysis.
-   Maintain reproducible experiments, documentation and a demonstrable end-to-end system.

Core: text classification, model comparison, robustness, explanations, shared API and web prototype. Secondary: desktop Chromium extension. Optional: URL extraction, Google News discovery, model comparison UI. Out of scope initially: automatic background scanning, mobile extensions, accounts, image/video detection, multilingual support, independent factual verification and production-scale deployment.

Agreed input direction: accept both short claims and complete articles through one text-input flow and one shared inference API. Complete articles are the primary research and demonstration target; short claims are also in scope and must be evaluated separately. Begin with one model where practical; separate backends or models are not required solely because text lengths differ. Accepting an input does not establish validated predictive performance on it. Until evaluated, clearly mark the relevant input type as experimental; do not silently remove article support from the planned scope if article data is delayed.

## 3. User experience

### Web application (main project website)

1.  User pastes a short claim or complete article into the same form and identifies its input type; optionally submits an article URL once extraction is implemented. Do not infer input type solely from text length.
2.  User reviews the text before submitting it, including any extracted content when URL extraction is available.
3.  System returns a predicted label, a score with its type and calibration status where available, influential features or validated highlights where available, and limitations specific to the input type.
4.  User can inspect a detailed explanation, model version and guidance to independently verify the content.

Pages: Analyse (`/`), Results (`/analysis`), Methodology (`/methodology`), Performance (`/performance`), and a secondary extension information page (`/extension`). No login or database is required for MVP.

### Browser extension (convenience interface)

1.  User opens an article in Chrome or another compatible desktop Chromium browser.
2.  User clicks the extension and selects Analyse current page or Analyse selected text.
3.  Extension extracts readable text locally, previews it and sends it to the shared API only after explicit user action.
4.  Side panel shows the same prediction and score as the website for identical text, input type and model version, a short explanation where available, and a verification warning. Full-page extraction uses article mode; selected text can be a claim or an excerpt, so ask the user to confirm its input type rather than assigning the parent article's label or evaluation status to it.
5.  Optional: open detailed results on the website using a short-lived opaque result ID, not article text in a URL.

If extraction fails, offer selected-text or manual-paste fallback. Do not bypass paywalls. Avoid broad browsing permissions, background collection and automatic transmission of private pages. Mobile access is primarily through the responsive website; desktop extension portability does not imply mobile support.

## 4. Proposed architecture

``` mermaid
flowchart TD
  W[Web application] --> A[Shared FastAPI service]
  E[Browser extension] --> A
  A --> P[Input validation and preprocessing]
  P --> M[Versioned NLP model]
  M --> C[Typed score and optional fitted calibration]
  M --> X[Feature attribution]
  C --> R[Shared response]
  X --> R
  R --> W
  R --> E
  D[Public datasets] --> T[Offline training and evaluation]
  T --> M
```

Training is offline and separate from inference. Load a frozen model at API startup. Use identical preprocessing and model versions for both clients. Do not retrain from user submissions. The API is the single source of truth for predictions.

Model metadata must distinguish accepted input types from evaluated input types. Both claims and articles can use the same inference adapter; attach an experimental warning for an accepted type without matching evaluation. Reject inputs only for documented technical limits or unsupported configurations. Prediction logging, feedback storage, automatic retraining and a model registry are not MVP requirements.

## 5. Proposed technology stack

  -------------------------------------------------------------------------------------------------------------
  Layer                   Proposed choice                              Reason
  ----------------------- -------------------------------------------- ----------------------------------------
  Research                Python, Jupyter, pandas, scikit-learn        Reproducible exploration and baselines

  Transformers            PyTorch, Hugging Face Transformers           Fine-tuning DistilBERT or RoBERTa

  Backend                 FastAPI, Pydantic, Uvicorn                   Typed shared HTTP API

  Web                     React + TypeScript + Vite                    Responsive standalone interface

  Extension               TypeScript, Manifest V3, Chrome APIs         Small desktop browser client

  Article extraction      Mozilla Readability (evaluate suitability)   Extract main readable content locally

  Testing                 pytest, Vitest, Playwright where useful      Model/API/UI regression checks

  Deployment              Docker; hosting provider TBD                 Portable, reproducible service

  Storage                 Local versioned artifacts initially          Avoid unnecessary database complexity
  -------------------------------------------------------------------------------------------------------------

Choose compatible package versions during setup and commit lockfiles. GPU availability, hosting costs and model licensing must be checked before selecting final infrastructure.

## 6. Repository structure

``` text
fake-news-detection/
├── README.md
├── PROJECT_PLAN.md
├── .gitignore
├── .env.example
├── data/
│   ├── raw/                 # ignored; dataset downloads
│   ├── processed/           # ignored; generated splits
│   └── README.md            # provenance, licences, download instructions
├── notebooks/               # exploratory analysis only
├── research/
│   ├── configs/
│   ├── prepare_data.py
│   ├── train_baseline.py
│   ├── train_transformer.py
│   ├── calibrate.py
│   ├── evaluate.py
│   └── explain.py
├── artifacts/               # keep large weights untracked; track manifests
├── reports/
│   ├── metrics/
│   ├── figures/
│   └── experiments.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── schemas.py
│   │   ├── routes.py
│   │   └── services/
│   │       ├── inference.py
│   │       └── explanation.py
│   ├── tests/
│   └── pyproject.toml
├── frontend/                # web app, browser extension, and shared packages
└── docs/
    ├── architecture.md
    ├── api.md
    ├── dataset-card.md
    └── model-card.md
```

For frontend structure and UI design, see [Frontend Design](FRONTEND_DESIGN.md). Maintain detailed frontend decisions in that document.

Keep notebooks for exploration; move repeatable experiments into scripts. Do not commit raw datasets, secrets or large model weights. Record artifact checksums, model versions and dataset split IDs. The root .gitignore excludes raw and processed data, serialized models/vectorisers and common model weight formats. Keep dataset split manifests, artifact checksums and model metadata outside the ignored data directories, for example under artifacts/ or reports/, using trackable JSON/YAML files. Check ignore coverage before introducing another artifact format.

## 7. Research and dataset plan

Prioritise a labelled article-level dataset with accessible article bodies, documented provenance and usable labels. Investigate FakeNewsNet as a candidate, verifying actual text availability and collection requirements before choosing it; links or headlines alone are not a complete-article dataset. Investigate Fakeddit only where its text format, labels and task are compatible. Use LIAR as a candidate for the separate short-claim evaluation and, if article data is delayed, for an initial pipeline baseline. These are candidates, not final dataset selections or verified downloads.

Both claims and articles remain in the product scope. A claim-only baseline may unblock API/UI development, but article results must be marked experimental until article-level evaluation is available, and the primary research milestone remains incomplete. Likewise, an article-trained model accepting short claims does not establish short-claim performance.

Keep article and claim evaluation sets separate and report dataset-specific label semantics. Do not blindly merge their training data or compare aggregate scores across incompatible labels/domains. If joint training is investigated, document label compatibility, sampling and a validation-based justification. An article label must not be copied onto arbitrary extracted sentences: an article can quote or refute a false claim. Claims and article bodies can share a model initially; evaluate whether that model generalises before adding specialised models.

Dataset preparation: - Record provenance, licence, label definitions, sample counts, missing content and available timestamps/source identifiers. - Decide binary versus multiclass formulation after inspection; document any label mapping and ambiguous labels. - Remove or group exact and near duplicates before splitting; avoid verdict/source leakage. - Establish fixed train/validation/test splits, with grouped or chronological tests where supported. - Fit vectorisers and all learned preprocessing only on training data. Use validation for tuning/calibration; keep test data untouched until evaluation. - Preserve a shared evaluation protocol across models.

### Model progression

  Model                          Role
  ------------------------------ -------------------------------------------
  Majority-class predictor       Sanity baseline
  TF-IDF + logistic regression   Interpretable initial baseline
  TF-IDF + linear SVM            Strong optional classical baseline
  DistilBERT                     Initial contextual transformer
  RoBERTa                        Additional comparison if resources permit

TF-IDF converts words or word sequences into weighted numeric features; classifiers learn patterns associated with labels. Transformers use contextual representations. Neither independently verifies factual truth.

Investigate word and bigram features, class imbalance, text length and truncation. For long articles, evaluate chunking or another aggregation approach rather than silently treating the first few sentences as the entire article. Choose final models using validation results, not test scores.

Define input-length limits per model. TF-IDF and transformer adapters need not use the same length strategy. If chunking is used, document and evaluate article-level aggregation; do not treat every chunk as independently labelled ground truth. Return explicit warnings when text is truncated or only partially analysed, and preserve the original text for presentation.

### Evaluation

Primary metric: macro F1. Also report accuracy, precision, recall, per-class F1, confusion matrix and inference latency. Evaluate calibration with reliability plots and Brier score or ECE where appropriate. Fit calibration on validation data; do not describe raw softmax or SVM margins as reliable probabilities. Test unfamiliar topics, sources, time periods and compatible external datasets where available. Report sample sizes, limitations and performance degradation; repeat runs where resources permit. Conduct qualitative error analysis for ambiguous claims, negation, topic shortcuts and out-of-domain language.

Report article and short-claim results separately, including sample counts, text-length distributions, dataset/label mapping, model version and calibration status. Use the same held-out split within each task when comparing models. Do not describe a model as calibrated for both input types based on calibration/evaluation for only one. Include quoted/refuted claims and mixed-content articles in qualitative error analysis; these checks do not substitute for labelled evaluation sets. Describe an unevaluated input type as experimental, rather than inventing a performance estimate or uncertainty threshold.

### Explainability

Start with linear-model feature contributions; investigate integrated gradients or SHAP for transformer predictions if feasible. Highlight influential spans and explain that they indicate model behaviour, not factual evidence. Check explanation stability and whether removing influential features changes predictions. Avoid generating unsupported factual explanations with an LLM.

## 8. Shared API contract (implementation target)

This section is the canonical planning contract for both clients and supersedes earlier conflicting endpoint/response examples. No API is implemented yet. Define Pydantic schemas and publish generated OpenAPI during implementation; keep this plan, frontend client and contract fixtures aligned with that schema.

-   `GET /health` --- service readiness.
-   `GET /v1/models` --- available model IDs/versions, class labels, accepted input types, evaluated input types with evaluation references, score/calibration metadata and input limits. Acceptance and evaluation status are separate fields.
-   `POST /v1/analyze` --- shared text inference endpoint.

Example request:

``` json
{"text":"Example article text supplied by the user.","input_type":"article","model":"default","include_explanation":true}
```

Illustrative response (not an actual model result):

``` json
{
  "prediction":"potentially_misleading",
  "score":{"value":0.78,"type":"uncalibrated_probability","class":"potentially_misleading"},
  "model_version":"example-only",
  "input_type":"article",
  "evaluation_status":"experimental",
  "explanation":null,
  "warnings":["This prediction is not factual verification.","Article performance has not been evaluated for this example model."]
}
```

Require `text` and `input_type` (`claim` or `article`); `model` defaults to `default` and `include_explanation` defaults to true. Input type describes the submitted content and its evaluation context; it does not require routing to different models. Reject unknown types rather than guessing from length. Resolve `default` to a documented concrete model version.

Define label semantics after dataset selection; `prediction` is a documented model class, with frontend display labels mapped explicitly. The example class and number are illustrative. `score` is nullable; when present, its type is `calibrated_probability`, `uncalibrated_probability` or `decision_score`, and `class` identifies the class it describes. Probabilities must be finite and within [0, 1]; decision scores must be finite and are not percentages. No score estimates factual truth. Return calibrated probabilities only where a fitted calibration procedure and matching input-type evaluation support that status.

`evaluation_status` is `evaluated` or `experimental` for the selected model and requested input type; it describes evaluation coverage, not whether an individual prediction is correct. Add a warning for experimental input types. `explanation` is null when unavailable; otherwise return `method` and `features`, each with `feature`, signed `contribution` and `supports_class`. Optional `highlights` inside `explanation` contain `start`, `end`, `text`, `contribution` and `supports_class` only when mapping is validated. Use zero-based Unicode code-point offsets with an exclusive end, referring to the exact submitted text; test frontend conversion. Feature contributions need not be in probability units.

Always return `warnings`, including the factual-verification limitation and any experimental, truncation or partial-analysis warnings. Do not imply abstention or out-of-distribution detection exists until implemented and evaluated. Validate empty, oversized and technically unsupported inputs; return structured errors shaped as `{"error":{"code":"invalid_input","message":"...","field":"text"}}`, with `field` nullable. Document stable error codes and HTTP statuses in OpenAPI, including validation (422), model unavailable (503), request too large (413) and rate limits (429) when enforced. Set timeouts, request limits, rate limits and appropriate CORS rules. Never expose secrets in clients. Render submitted text as text, not executable HTML.

URL extraction is optional and should be a separate endpoint with protections against SSRF (block private/loopback/link-local addresses, validate redirects and DNS, cap response sizes and timeouts). Prefer manual text and local extension extraction for MVP.

## 9. Implementation roadmap

  ------------------------------------------------------------------------------------------------------------------------------------------------------
  Phase                   Work                                                           Completion gate
  ----------------------- -------------------------------------------------------------- ---------------------------------------------------------------
  0                       Confirm scope, initialise repo, environments, dataset access   README, dataset inventory, runnable setup

  1                       Data exploration and leakage-aware splits                      Reproducible dataset manifest and splits

  2                       TF-IDF baseline and evaluation                                 Saved model, metrics, repeatable inference

  3                       Shared API and web MVP                                         Text input to real model output end-to-end

  4                       Transformer comparison and calibration                         Comparable metrics, selected model, documented confidence

  5                       Explanations and robustness evaluation                         Attribution output, error analysis, robustness report

  6                       Browser extension                                              User-triggered extraction, shared API, fallback, parity tests

  7                       Deployment, integration tests, final report/demo               Reproducible demo and documented limitations
  ------------------------------------------------------------------------------------------------------------------------------------------------------

Suggested sequencing, not a fixed calendar: complete phases 0--3 first; prioritise research phases 4--5 over extension polish. Begin the extension only once the API contract is stable. Reconcile dates with the current supervisor-approved timeline and official FYP deadlines before committing. If time is limited, deliver the web prototype and robust model evaluation first.

### Development sequencing and worktrees

1. Establish the foundation in one worktree: document input scope and dataset access, prepare reproducible splits, train the majority and TF-IDF/logistic-regression baselines, and save a repeatable inference artifact with metadata. Prefer article data; an explicitly claim-only initial baseline is allowed to unblock development, with article evaluation still outstanding.
2. Agree the shared API schema above before parallel client/server development. Commit the shared foundation and agreed planning documents so both branches inherit them; uncommitted files are not automatically present in another worktree.
3. For simultaneous developers or coding sessions, use two branches/worktrees: `codex/backend-baseline` owns `research/`, artifacts/metadata, `backend/` and relevant tests; `codex/frontend-web` owns `frontend/`, request states, results and the API client. Each worktree contains the whole repository. One worktree is sufficient for sequential solo development.
4. Assign one owner to schema changes and integrate them into both branches before depending on them. Frontend fixtures must match the contract and be clearly labelled as development data. Do not create all proposed shared frontend packages until they contain useful code.
5. Run the API from the backend worktree and web server from the frontend worktree, with explicit API base URL and CORS configuration. Keep environments/build outputs separate and configure model artifact paths explicitly. Integrate at small milestones and verify real text-to-prediction flow before extension work.

Phase 3 is complete only when pasted text reaches the real saved model and the UI displays prediction, typed score when available, model version, evaluation status and limitations, with validation/retry states. Exercise both claims and articles; label any unevaluated type experimental. This integration gate does not replace the article-level evaluation gate. Transformers and advanced explanation work can follow the baseline web demo; no database, URL fetching or extension is required for that demo.

## 10. Testing and acceptance criteria

### Backend unit tests

Use `pytest` and place isolated backend tests in `backend/tests/unit/`. Replace model inference, artifact access and external HTTP calls with controlled fixtures or test doubles. Unit tests must run offline without a GPU, downloaded model weights or a running API server.

- **Request validation:** accept supported text/input-type/model combinations; reject empty or whitespace-only text, oversized input, unsupported input types, unknown model IDs and malformed fields according to the API contract. Test boundary lengths.
- **Inference orchestration:** pass validated input and options to the correct preprocessing/model adapter; map model class indices to the documented labels; return the selected model version, input type, evaluation status and experimental/length warnings. Exercise both accepted input types even when only one is evaluated.
- **Score handling:** distinguish calibrated/uncalibrated probabilities from decision scores; preserve unavailable scores as null; reject non-finite scores and out-of-range probability values. Verify calibration metadata matches the requested input type. Test uncertain-result thresholds at their boundaries only if implemented.
- **Explanation responses:** preserve signed contributions, validate offsets against the original text and handle overlapping spans, Unicode, missing explanations and truncated input without returning misleading highlights.
- **Failure handling:** translate known model, artifact and upstream failures into the documented service errors; avoid exposing stack traces, credentials or submitted article text. Test that unavailable models cannot produce a successful prediction response.
- **Configuration and readiness:** validate required settings and model-manifest compatibility; report readiness only when required inference resources are available. Use temporary files for artifact-related cases.
- **Optional URL extraction:** when implemented, test URL/address validation, redirect checks, size limits and timeout handling using mocked DNS/HTTP responses; include private, loopback and link-local destinations.

### ML unit tests

Use `pytest` and place tests in `research/tests/unit/`. Use tiny synthetic datasets, fixed seeds and lightweight local estimators or model/tokenizer stubs. These tests verify data and algorithm behaviour; they do not establish real-world model quality.

- **Dataset validation and label mapping:** verify required fields, missing/invalid records, explicit label conversions and ambiguous-label handling. Unknown labels must not silently become a valid class.
- **Preprocessing:** check agreed normalisation on punctuation, whitespace, Unicode and empty input. Verify training and inference use the same preprocessing configuration and preserve or explicitly map original-text offsets where explanations require them.
- **Duplicate handling and splitting:** check exact/near-duplicate grouping on known examples, disjoint split identifiers, fixed-seed reproducibility and group/time separation where configured. Test small or imbalanced inputs and invalid split configurations.
- **Leakage prevention:** use a training/validation fixture with validation-only tokens to verify vectorisers learn only from training data. Verify held-out records are not passed to fitting/tuning functions and test data is excluded from calibration.
- **Inference adapters:** verify feature/token shapes, class ordering, batching and input-length limits. Test truncation warnings and deterministic chunk aggregation if implemented. Transformer adapter tests use stubs rather than downloading or fine-tuning a model.
- **Metrics and calibration:** compare precision, recall, macro F1 and confusion matrices against hand-calculated fixtures; test absent classes and zero denominators. Check probability bounds, class order and explicit calibrated/uncalibrated metadata.
- **Feature attribution:** verify signed linear contributions against a small known example, including class orientation, n-gram overlaps and unsupported explanation methods. Use numerical tolerances for floating-point comparisons.
- **Artifact contracts:** validate required manifest fields, preprocessing/model versions, class labels and checksums; reject mismatched or incomplete artifacts. Verify save/load prediction parity using a tiny local estimator and temporary files.

### Test execution and boundaries

Run relevant backend and ML unit tests at each implementation completion gate, rather than deferring them to deployment. Once these directories exist, document these repository-root commands in the README:

```sh
python -m pytest backend/tests/unit
python -m pytest research/tests/unit
```

Document the required environment/dependencies for each command. Unit-test failures block completion of the affected milestone. Add regression cases for fixed defects and cover meaningful normal, boundary and failure behaviour; avoid tests that merely repeat implementation details.

Keep HTTP route/status/response-contract checks, application startup with real artifacts, and real model save/load workflows in separate integration tests. Web/extension user journeys belong in end-to-end tests. Real-dataset accuracy, generalisation, calibration quality and latency belong in reproducible model evaluation, not unit-test assertions. Link frontend unit-test requirements to [Frontend Design](FRONTEND_DESIGN.md).

### Acceptance criteria

-   Relevant backend and ML unit tests pass, with commands and results recorded at each implementation completion gate.
-   Dataset preparation and training can be rerun from documented commands and fixed configurations.
-   No known duplicate or verdict leakage across evaluation splits.
-   At least one classical baseline and one transformer evaluated on the same compatible split, subject to compute availability.
-   Metrics, calibration status, limitations and model versions are recorded separately for articles and short claims; any unevaluated type is explicitly experimental. Article-level evaluation is required to complete the primary research target, even if a claim-only baseline unblocks the web demo.
-   Both clients produce the same prediction for identical text, input type and model version (within documented numerical tolerance).
-   Empty input, network failure, technically unsupported configurations and oversized text have understandable error states. Unevaluated claims/articles remain accepted within model limits and receive experimental warnings.
-   Extension sends text only after user action; no unnecessary permissions or persistent browsing logs.
-   Results clearly distinguish model prediction from verified fact; no automatic accusation or takedown.
-   Website works on desktop and mobile; extension tested on representative supported desktop news pages and selection fallback.

## 11. Deployment and privacy

Local first: run API, web dev server and unpacked extension. Deploy a frozen inference service only after testing memory and latency requirements. Use HTTPS and environment-specific API base URLs. Keep model weights in a suitable artifact store or container image as appropriate. Do not store article text by default; avoid logging request bodies. Disclose that text is transmitted to the backend before analysis. If history or shared result IDs are later added, specify retention, access controls and deletion. No analytics or user tracking is required for MVP.

## 12. Risks and mitigations

  ---------------------------------------------------------------------------------------------------
  Risk                                Mitigation
  ----------------------------------- ---------------------------------------------------------------
  Claim/article mismatch             Evaluate separately; mark unevaluated input types experimental

  Dataset bias or leakage             Audit labels, sources and duplicates; grouped tests

  Overconfident predictions           Calibration, uncertainty messaging, human review

  Limited compute                     Start with classical baseline and smaller transformer

  Unreliable extraction               Preview extracted text and offer manual fallback

  Extension scope creep               Desktop Chromium only; secondary deliverable

  Misleading explanations             Label as feature attribution, not evidence

  Hosting cost or latency             Benchmark locally, freeze a smaller model if necessary
  ---------------------------------------------------------------------------------------------------

## 13. References and research starting points

These are research starting points carried over from the proposal, not a fresh bibliographic verification in this blueprint. Use the official publication records to confirm metadata and cite in IEEE first-appearance order in the report.

-   LIAR: https://aclanthology.org/P17-2067/
-   FakeNewsNet: https://doi.org/10.1089/big.2020.0062
-   Fakeddit: https://aclanthology.org/2020.lrec-1.755/
-   DistilBERT: https://arxiv.org/abs/1910.01108
-   RoBERTa: https://arxiv.org/abs/1907.11692
-   Temporal generalisation: https://aclanthology.org/2023.genbench-1.6/
-   Calibration: https://proceedings.mlr.press/v70/guo17a.html
-   SHAP: https://proceedings.neurips.cc/paper_files/paper/2017/hash/8a20a8621978632d76c43dfd28b67767-Abstract.html

## 14. First laptop session / coding-agent instructions

1.  Inspect the existing repository before creating or replacing files; preserve any existing work.
2.  Place this document at repository root as `PROJECT_PLAN.md` and create/update README with setup instructions.
3.  Confirm Python/Node versions and dataset availability. Initialise only missing project directories and dependency files.
4.  Implement Phase 1, then the TF-IDF + logistic regression baseline with reproducible splits and metrics. Prioritise article data; use claim data to unblock an initial baseline only with the evaluation limits documented.
5.  Save the model/vectoriser together with a manifest. Agree the shared API schema, then implement the inference endpoint and tests.
6.  Build a minimal web client accepting claims and articles against the real endpoint. Follow the worktree guidance for concurrent work. Mock responses are acceptable only for UI development and must be clearly labelled.
7.  Stop at each completion gate, report changed files, commands, test results, blockers and next steps. Do not implement every phase in one unreviewed change.

Suggested prompt for Codex:

> Read PROJECT_PLAN.md and inspect the current repository. Treat the document as the proposed project direction, not permission to overwrite existing work. Identify the current implementation state and propose the smallest next milestone. Start with reproducible dataset preparation and the TF-IDF baseline if they do not exist. Explain file changes, run available tests, and document blockers. Do not fabricate datasets, evaluation metrics or model predictions. Prioritise the NLP research and shared backend before the browser extension.

## 15. Open decisions

-   Final article-level and short-claim datasets, text availability and label formulation. Both input types are in scope; articles remain the primary research target.
-   Existing repository state and supervisor approval of extension scope.
-   Final model, explanation method, calibration procedure and supported input lengths.
-   GPU and hosting budget; deployment provider and domain.
-   Whether optional URL extraction or Google News integration is worth the additional effort.

No implementation, experiments, live source verification or deployment has been performed as part of creating this blueprint.
