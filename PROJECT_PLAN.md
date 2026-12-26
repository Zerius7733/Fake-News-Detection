# Fake News Detection with NLP --- Project Blueprint

## 1. Project overview

Develop and evaluate an explainable NLP-based system that flags potentially misleading English-language news content. Demonstrate it through a standalone web application and a complementary browser extension. Both interfaces use the same backend and trained models. This is a decision-support research prototype, not an automated fact-checker or a production service.

This blueprint extends the existing FYP project plan. Technology choices, API contracts and milestones below are proposed implementation decisions, not previously approved academic requirements.

## 2. Objectives and scope

-   Review existing fake news detection research and publicly available datasets.
-   Establish a majority-class baseline and an explainable TF-IDF + logistic regression classifier; compare additional models only after the core system is evaluated.
-   Evaluate predictive performance, confidence calibration and generalisation to unfamiliar content.
-   Explain which textual features influence predictions, without presenting them as verified evidence.
-   Build a web application for detailed analysis and a browser extension for convenient in-page analysis.
-   Maintain reproducible experiments, documentation and a demonstrable end-to-end system.

Core: binary text classification, measured predictive performance and confidence calibration, faithful feature explanations, a shared API and a web prototype. Secondary: desktop Chromium extension. Optional: transformer/SVM comparisons, URL extraction, Google News discovery and model comparison UI. Transformer comparison is not a prerequisite for the agreed four-part output; check separate academic requirements before dropping it from an assessed deliverable. Out of scope initially: automatic background scanning, mobile extensions, accounts, image/video detection, multilingual support, independent factual verification and production-scale deployment.

Agreed input direction: accept both short claims and complete articles through one text-input flow and one shared inference API. Complete articles are the primary research and demonstration target; short claims are also in scope and must be evaluated separately. Begin with one model where practical; separate backends or models are not required solely because text lengths differ. Accepting an input does not establish validated predictive performance on it. Until evaluated, clearly mark the relevant input type as experimental; do not silently remove article support from the planned scope if article data is delayed.

### Required result and research questions

The core user-facing result has four parts:

| Part | Planned behaviour |
|---|---|
| Prediction | Display "Likely reliable" or "Potentially misleading", mapped from documented binary training labels. "Likely reliable" describes resemblance to the dataset class, not verified factual truth. |
| Confidence | Display the estimated probability of the displayed class as "Model confidence: 76%" only after calibration has been evaluated for that input type; the number here is illustrative. Before then, label it "Uncalibrated model probability" or show confidence unavailable. |
| Textual features influencing prediction | Show the strongest actual word/phrase contributions for the submitted text, including opposing contributions where available. These explain the model, not factual evidence. |
| Recommendation | Always display "Further verification required" for both classes. This is fixed guidance, not a learned recommendation or a confidence-dependent rule. |

Research questions: (1) How well does TF-IDF + logistic regression classify the selected labelled article dataset relative to a majority-class baseline? (2) How does performance and calibration change for separately evaluated short claims and, where data permits, unfamiliar sources/topics? (3) Which local textual features influence decisions, and do the explanations faithfully reflect the linear model's computation? No user study or factual-verification claim is required to answer these questions. Report limitations when compatible cross-domain data is unavailable.

## 3. User experience

### Web application (main project website)

1.  User pastes a short claim or complete article into the same form and identifies its input type; optionally submits an article URL once extraction is implemented. Do not infer input type solely from text length.
2.  User reviews the text before submitting it, including any extracted content when URL extraction is available.
3.  System displays the four-part result above, with score/calibration status and limitations specific to the input type. Inline highlights are optional; faithful ranked textual contributions are required for the completed core classifier, with an explicit unavailable state for exceptional inputs.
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

  Transformers (optional) PyTorch, Hugging Face Transformers           Later DistilBERT or RoBERTa comparison

  Backend                 FastAPI, Pydantic, Uvicorn                   Typed shared HTTP API

  Web                     React + TypeScript + Vite                    Responsive standalone interface

  Extension               TypeScript, Manifest V3, Chrome APIs         Small desktop browser client

  Article extraction      Mozilla Readability (evaluate suitability)   Extract main readable content locally

  Testing                 unittest; Vitest/Playwright for future UI    Model/API/UI regression checks

  Deployment              Docker; hosting provider TBD                 Portable, reproducible service

  Storage                 Local versioned artifacts initially          Avoid unnecessary database complexity
  -------------------------------------------------------------------------------------------------------------

Choose compatible package versions during setup and commit lockfiles. GPU availability, hosting costs and model licensing must be checked before selecting final infrastructure.

## 6. Repository structure

``` text
fake-news-detection/
├── README.md
├── PROJECT_PLAN.md
├── AGENTS.md                # repository instructions for coding agents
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
│   ├── train_transformer.py  # optional future comparison; not implemented
│   ├── calibrate.py
│   ├── evaluate.py
│   └── explain.py
├── artifacts/               # track frozen ISOT v1 models and manifests
├── reports/
│   ├── metrics/
│   ├── figures/
│   └── experiments.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── schemas.py
│   │   ├── config.py
│   │   ├── errors.py
│   │   ├── middleware.py
│   │   ├── routes.py
│   │   └── services/
│   │       ├── inference.py
│   │       └── explanation.py
│   ├── tests/               # unit/ and integration/
│   ├── requirements.txt     # compatible pinned installation alternative
│   ├── requirements-dev.txt
│   └── pyproject.toml
├── frontend/                # web app, browser extension, and shared packages
└── docs/
    ├── architecture.md
    ├── api.md
    ├── dataset-card.md
    └── model-card.md
```

For frontend structure and UI design, see [Frontend Design](FRONTEND_DESIGN.md). The [web workspace](frontend/README.md) contains the website and shared API client. Optional transformer code is deferred until a justified experiment. `notebooks/` is for exploration only.

The backend now follows the routes/services layout above; [architecture documentation](docs/architecture.md) explains the boundaries. Extra supporting files and specialised report folders are allowed. New figures belong under `reports/figures/`; completed calibration/test figures also retain their original `reports/metrics/` locations because frozen provenance records those paths. Matching copies and the [figure index](reports/figures/README.md) provide the planned figure location without rewriting completed experiments. Dependency metadata lives in `backend/pyproject.toml`, with consistent pinned requirements retained for compatibility.

Keep notebooks for exploration; move repeatable experiments into scripts. Do not commit raw datasets, secrets or large model weights. Record artifact checksums, model versions and dataset split IDs. The root .gitignore excludes raw and processed data, serialized models/vectorisers and common model weight formats, with explicit exceptions for the three frozen ISOT v1 `.joblib` files. Keep dataset split manifests, artifact checksums and model metadata outside the ignored data directories, for example under artifacts/ or reports/, using trackable JSON/YAML files. Check ignore coverage before introducing another artifact format.

## 7. Research and dataset plan

Prioritise a labelled article-level dataset with accessible article bodies, documented provenance and usable labels. Investigate FakeNewsNet as a candidate, verifying actual text availability and collection requirements before choosing it; links or headlines alone are not a complete-article dataset. Investigate Fakeddit only where its text format, labels and task are compatible. Use LIAR as a candidate for the separate short-claim evaluation and, if article data is delayed, for an initial pipeline baseline. These are candidates, not final dataset selections or verified downloads.

Both claims and articles remain in the product scope. A claim-only baseline may unblock API/UI development, but article results must be marked experimental until article-level evaluation is available, and the primary research milestone remains incomplete. Likewise, an article-trained model accepting short claims does not establish short-claim performance.

Keep article and claim evaluation sets separate and report dataset-specific label semantics. Do not blindly merge their training data or compare aggregate scores across incompatible labels/domains. If joint training is investigated, document label compatibility, sampling and a validation-based justification. An article label must not be copied onto arbitrary extracted sentences: an article can quote or refute a false claim. Claims and article bodies can share a model initially; evaluate whether that model generalises before adding specialised models.

### Dataset selection and preparation gate

The task is binary; dataset inspection determines a defensible label mapping, not a new multiclass product scope. Do not force ambiguous truth ratings into two classes without justification. Exclude, retain only for separate analysis, or reject incompatible labels explicitly. Publisher-level reliability labels do not automatically establish article truthfulness. Keep article and claim datasets separate initially; evaluate a shared classifier across them only if their mapped labels measure sufficiently compatible targets.

For each candidate record: official source/version, access procedure, licence and redistribution terms, label meaning and annotation unit, available full-text fields, usable counts per class, missing-body rate, length distribution, source/date coverage, duplicates and potential verdict/source leakage. A primary article dataset must contain usable article bodies and a defensible article-level classification target. Audit a documented sample from each class against its claimed schema before bulk preparation. Select an accessible alternative if a candidate requires unavailable content, credentials or unclear permitted use. Do not invent a universal minimum sample count; document class/group coverage and whether all evaluation partitions are viable.

Canonical records use `record_id` (dataset-namespaced), `dataset_id`, `dataset_version`, `input_type`, `text_original`, `label_original`, `label_binary`, `source_id`, `published_at` and `duplicate_group_id`. Source/date values may be null when unavailable. Store split membership in a separate manifest. Use stable identifiers or a versioned content-hash rule where source IDs are absent. Preserve original text, record exclusion reasons and keep any normalised model text reproducibly derived. The classifier receives text only; labels, IDs, URLs, publisher metadata and fact-check verdict fields must not become accidental model features. The baseline uses body text for articles and statement text for claims; headline concatenation is a documented later experiment so training and pasted-text inference remain aligned.

Preparation is complete when `data/README.md` documents provenance/access, `docs/dataset-card.md` documents labels and limitations, versioned preparation config and a tracked split manifest reproduce record assignments, and a report records counts/exclusions, class balance, lengths and overlap checks. Generated raw/processed text stays ignored. Decide near-duplicate normalisation, similarity method and threshold on a documented audit sample, record them in config, then freeze them before training.

### Split, tuning and calibration protocol

- Prefer official benchmark splits when available, auditing duplicates and leakage across them. If repairing contaminated splits, version the repair and report results as a modified protocol rather than directly equivalent to published benchmark scores.
- Without official splits, the provisional default is 70% training, 10% tuning/validation, 10% calibration and 10% final test, with seed 42 and duplicate groups kept intact. Class/group counts may require a documented alternative; do not freeze these ratios until the dataset audit establishes feasibility. Record realised counts. Keep claims and articles separate, including their held-out evaluation records.
- Use source-grouped or chronological holdouts where metadata permits; report what each split measures. A random split alone does not establish performance on unseen publishers. If official splits are retained, add a separate source/time robustness experiment where feasible rather than silently changing the benchmark.
- Fit TF-IDF vocabulary/IDF and classifier parameters on training data only. Select feature settings, regularisation and class weighting on tuning data. Keep calibration data out of model/hyperparameter fitting and final test data out of all tuning, fitting and calibration. Do not reuse claim evaluation examples in article training or vice versa.
- For the core binary classifier, start with sigmoid calibration of the frozen selected model on the calibration partition. Report uncalibrated and calibrated probability quality, including Brier score and a reliability plot, on held-out data. If partitions are too small, document a leakage-safe cross-validation alternative before fitting. Calibration status is input-type-specific; do not claim calibration transfers from articles to claims without matching assessment.
- Select the displayed class from the final returned probability distribution (default binary boundary 0.5; document tie handling), and report confidence for that class. Use the same rule in evaluation and serving. No abstention or tuned warning threshold is required for the core output. Any later threshold tuning uses tuning data, not the calibration or test partition.

### Model progression

  Model                          Role
  ------------------------------ -------------------------------------------
  Majority-class predictor       Sanity baseline
  TF-IDF + logistic regression   Interpretable initial baseline
  TF-IDF + linear SVM            Strong optional classical baseline
  DistilBERT                     Optional contextual comparison after the core classifier
  RoBERTa                        Optional further comparison if resources permit

TF-IDF converts words or word sequences into weighted numeric features; classifiers learn patterns associated with labels. Transformers use contextual representations. Neither independently verifies factual truth.

### Deferred experiment: transformer comparison

Recorded direction: investigate a transformer after the baseline web demo is working. This is planned research, not an implemented model or a prerequisite for frontend development. Begin by assessing a smaller candidate such as DistilBERT; record hardware, memory, model licence and training cost before committing to a run.

- Keep the current TF-IDF/logistic-regression model, calibration and completed test evaluation frozen. Give the transformer its own run ID, configuration, artifacts and provenance; do not replace the served model automatically.
- Use training/validation data for fitting and selection, with leakage-safe model-specific calibration. Define the complete-article token limit and any chunking/aggregation policy explicitly; record truncation or partial coverage rather than silently dropping text.
- Since the existing ISOT test outcomes have already been inspected, predefine a fresh untouched evaluation set and compare both the frozen baseline and the selected transformer on it. Audit overlap with all development data. Existing test results remain historical evidence and must not guide new tuning.
- Compare macro/per-class F1, accuracy, confidence calibration, inference latency and memory, plus explanation fidelity and implementation cost. Assess unfamiliar sources/topics/time periods where suitable labelled data is available. Evaluate short claims separately and retain experimental status until supported by matching evidence.
- Use an appropriate transformer attribution method and validate it; the current linear coefficient explanation cannot be reused as if it explained a transformer. Adopt a new model only when measured benefits justify the trade-offs.

Core preprocessing defaults: preserve original text for display; let the fitted TF-IDF pipeline apply its documented lowercasing/tokenisation consistently in training and serving. Start without stemming, stop-word removal or manual suspicious-word rules. Inspect negation, numeric claims and punctuation-related failures rather than assuming cleaning improves accuracy. A bounded initial tuning grid compares word unigrams versus unigrams+bigrams, logistic-regression C values 0.1/1/10, and class weighting none versus balanced (12 configurations). Record tokenisation, feature limits, convergence settings and actual resource use; adjust this provisional grid only from training/tuning evidence and available memory.

Investigate word and bigram features, class imbalance, text length and truncation. For long articles, evaluate chunking or another aggregation approach rather than silently treating the first few sentences as the entire article. Choose final models using validation results, not test scores.

Define input-length limits per model. TF-IDF and transformer adapters need not use the same length strategy. If chunking is used, document and evaluate article-level aggregation; do not treat every chunk as independently labelled ground truth. Return explicit warnings when text is truncated or only partially analysed, and preserve the original text for presentation.

### Evaluation

Primary metric: macro F1. Also report accuracy, precision, recall, per-class F1, confusion matrix and inference latency. Evaluate calibration with reliability plots and Brier score or ECE where appropriate. Fit calibration on the dedicated calibration partition (or the documented cross-validation alternative), not the tuning or final test partition; do not describe raw softmax or SVM margins as reliable probabilities. Test unfamiliar topics, sources, time periods and compatible external datasets where available. Report sample sizes, limitations and performance degradation; repeat runs where resources permit. Conduct qualitative error analysis for ambiguous claims, negation, topic shortcuts and out-of-domain language.

Report article and short-claim results separately, including sample counts, text-length distributions, dataset/label mapping, model version and calibration status. Use the same held-out split within each task when comparing models. Do not describe a model as calibrated for both input types based on calibration/evaluation for only one. Include quoted/refuted claims and mixed-content articles in qualitative error analysis; these checks do not substitute for labelled evaluation sets. Describe an unevaluated input type as experimental, rather than inventing a performance estimate or uncertainty threshold.

### Explainability

Start with linear-model feature contributions; investigate integrated gradients or SHAP for transformer predictions if feasible. Highlight influential spans and explain that they indicate model behaviour, not factual evidence. Check explanation stability and whether removing influential features changes predictions. Avoid generating unsupported factual explanations with an LLM.

For the core logistic-regression model, orient coefficients to the documented class and compute each present feature's contribution as TF-IDF value multiplied by its coefficient. Initially show up to five strongest contributions toward the displayed class and up to five opposing contributions, omitting zero-valued features. Include an explicit empty/unavailable state when no learned features match. Contributions explain the pre-calibration decision score; they are not percentages of the displayed probability. Verify that all contributions plus the intercept reconstruct the underlying binary decision score within numerical tolerance. When calibration changes the final class, retain the actual coefficient signs and clearly indicate which class each contribution supports. Keep the fitted classifier and calibrator accessible separately so calibration does not hide the explanation path. Inline highlighting can follow later if offset mapping is validated.

### Success criteria and experiment records

Research completion requires reproducible preparation, a held-out majority-baseline comparison, macro/per-class F1 and confusion matrix, confidence-quality results, faithful local explanations and documented error analysis. Do not promise an arbitrary accuracy percentage before inspecting the data. Select candidates using validation performance and practical inference cost; evaluate the chosen model once the protocol is frozen. Poor test results must be reported and may require narrowing claims or retaining experimental status, rather than repeatedly selecting against the same test set.

`evaluation_status: evaluated` means a referenced evaluation exists; it is not a quality approval. Report measured performance and limitations even when it is poor. The completed four-part demonstration must show honest probability labelling and actual feature contributions for ordinary supported inputs. A system integration milestone can pass while model quality remains inadequate for stronger reliability claims. If an optional transformer does not improve the validation trade-off, keep logistic regression and report the comparison as a valid result.

For each reported run record the code revision, dependency/runtime versions, hardware, seed, full configuration, dataset/version, label mapping, split-manifest checksum, model checksum, calibration method/coverage and metrics. Start with seed 42 for the deterministic baseline; report extra seeds for stochastic models if resources permit. Measure inference latency on documented hardware and representative lengths, including explanation/calibration overhead. Establish a practical response-time and memory budget from that benchmark before hosting; no unsupported numerical service target is assumed here.

## 8. Shared API contract (implemented core)

The FastAPI core is implemented. The [API documentation](docs/api.md), [Pydantic schemas](backend/app/schemas.py) and [generated OpenAPI](docs/openapi.json) describe the concrete contract for both clients and supersede earlier illustrative examples. The frozen selected model is served through `default` or `isot-tfidf-lr-sigmoid-v1`; offline comparison baselines are not served. Keep frontend fixtures aligned with this schema.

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
  "prediction":"fake",
  "display_label":"Potentially misleading",
  "score":{"value":0.78,"type":"calibrated_probability","class":"fake"},
  "model_version":"isot-tfidf-lr-sigmoid-v1",
  "input_type":"article",
  "evaluation_status":"evaluated",
  "explanation_version":"linear-local-v1",
  "explanation":null,
  "recommendation":"Further verification required",
  "warnings":["Illustrative placeholder only; actual warnings describe factual-verification and domain limitations."]
}
```

Require `text` and `input_type` (`claim` or `article`); `model` defaults to `default` and `include_explanation` defaults to true. Input type describes the submitted content and its evaluation context; it does not require routing to different models. Reject unknown types rather than guessing from length. Resolve `default` to a documented concrete model version.

The selected model returns `real` / `fake`, mapped to "Likely reliable" / "Potentially misleading" in `display_label`. The example number and warnings above are illustrative; null explanation corresponds to explicitly requesting omission. Successful responses from this model always include a finite [0,1] `score` for the predicted class. Articles use `calibrated_probability`; claims use `uncalibrated_probability` with experimental coverage because the article-fitted sigmoid has not been validated on claims. This label describes unvalidated claim calibration, not a separate unsigmoided model. No score estimates factual truth. Nullable scores and `decision_score` remain possible future-adapter concepts and are not accepted in the current response schema.

`evaluation_status` is `evaluated` or `experimental` for the selected model and requested input type; it describes evaluation coverage, not whether an individual prediction is correct. Add a warning for experimental input types. `explanation` is null when unavailable; otherwise return `method` and `features`, each with `feature`, signed `contribution` and `supports_class`. Optional `highlights` inside `explanation` contain `start`, `end`, `text`, `contribution` and `supports_class` only when mapping is validated. Use zero-based Unicode code-point offsets with an exclusive end, referring to the exact submitted text; test frontend conversion. Feature contributions need not be in probability units.

Always return `warnings`, including the factual-verification limitation and any experimental, truncation or partial-analysis warnings. Do not imply abstention or out-of-distribution detection exists until implemented and evaluated. Validate empty, oversized and technically unsupported inputs; return structured errors shaped as `{"error":{"code":"invalid_input","message":"...","field":"text"}}`, with `field` nullable. Document stable error codes and HTTP statuses in OpenAPI, including validation (422), model unavailable (503), request too large (413) and rate limits (429) when enforced. Set timeouts, request limits, rate limits and appropriate CORS rules. Never expose secrets in clients. Render submitted text as text, not executable HTML.

Always return `recommendation: "Further verification required"` for successful predictions, regardless of class or confidence. The client maps model classes to the agreed display labels and reads `score.type` to choose "Model confidence" versus "Uncalibrated model probability". Keep the typed `score` contract rather than introducing a second unsynchronised `confidence` number. A nullable explanation supports intermediate development and exceptional failures; normal completed core predictions must include real linear feature contributions.

URL extraction is optional and should be a separate endpoint with protections against SSRF (block private/loopback/link-local addresses, validate redirects and DNS, cap response sizes and timeouts). Prefer manual text and local extension extraction for MVP.

## 9. Implementation roadmap

| Phase | Work | Completion gate |
|---|---|---|
| 0 | Dataset feasibility, environment and research protocol | Candidate inventory, binary target/mapping proposal, hardware inventory and runnable setup |
| 1 | Data audit and leakage-aware preparation | Dataset card, frozen preparation config, split manifest and audit report |
| 2 | Majority baseline, TF-IDF/logistic regression, calibration and linear explanations | Saved inference pipeline and manifest; held-out classification/calibration results; contribution checks |
| 3 | Shared API and core web MVP | Real text produces all four agreed result parts, honest confidence labels, input-specific limitations and tested failure states |
| 4 | Error analysis and robustness report | Recorded failure modes, separate article/claim evaluation where compatible, and research limitations |
| 5 (optional) | Transformer/SVM comparison | Comparable split/metrics and justified model choice; required only if separately mandated academically |
| 6 (secondary) | Browser extension | User-triggered extraction, shared API, fallback and parity tests |
| 7 | Reproducible packaging and final report/demo | Setup/run documentation, model/dataset cards, recorded checks and a working demonstration; public hosting optional |

Complete phases 0--4 for the core classifier/web project. Basic calibration assessment and linear explanations are part of the core, not delayed until transformer work. Develop advanced explanation methods only for models that require them. The extension and optional model comparisons follow a stable core; prioritise research evidence over interface polish. Reconcile dates and assessed deliverables with the supervisor-approved timeline before committing to secondary work.

### Schedule and resource decisions still needed

The remaining user-specific facts are the official proposal/progress/final-report/demo deadlines, weekly time available, supervisor-required model comparisons, available RAM/CPU/GPU and access to external compute. Record them before assigning calendar dates or promising optional deliverables. Plan the TF-IDF baseline to run locally without requiring a GPU; confirm runtime/package compatibility during setup. GPU availability is not a blocker for dataset discovery or the core classical classifier. Hosting provider/domain and paid compute are deferred until a measured need exists. Do not invent deadlines, hardware or budget.

### Development sequencing and worktrees

1. Establish the foundation in one worktree: document input scope and dataset access, prepare reproducible splits, train the majority and TF-IDF/logistic-regression baselines, and save a repeatable inference artifact with metadata. Prefer article data; an explicitly claim-only initial baseline is allowed to unblock development, with article evaluation still outstanding.
2. Agree the shared API schema above before parallel client/server development. Commit the shared foundation and agreed planning documents so both branches inherit them; uncommitted files are not automatically present in another worktree.
3. For simultaneous developers or coding sessions, use two branches/worktrees: `codex/backend-baseline` owns `research/`, artifacts/metadata, `backend/` and relevant tests; `codex/frontend-web` owns `frontend/`, request states, results and the API client. Each worktree contains the whole repository. One worktree is sufficient for sequential solo development.
4. Assign one owner to schema changes and integrate them into both branches before depending on them. Frontend fixtures must match the contract and be clearly labelled as development data. Do not create all proposed shared frontend packages until they contain useful code.
5. Run the API from the backend worktree and web server from the frontend worktree, with explicit API base URL and CORS configuration. Keep environments/build outputs separate and configure model artifact paths explicitly. Integrate at small milestones and verify real text-to-prediction flow before extension work.

Phase 3 is complete only when pasted text reaches the real saved model and the UI displays the four-part result: prediction, correctly labelled class probability, actual local textual contributions (or an explicit exceptional unavailable state), and the fixed verification recommendation. Include model version, evaluation status, limitations and validation/retry states. Exercise both claims and articles; label any unevaluated type experimental. This integration gate does not replace the article-level evaluation gate. Optional transformers and their advanced explanation work can follow the baseline web demo; no database, URL fetching or extension is required for that demo.

## 10. Testing and acceptance criteria

### Backend unit tests

Use the existing standard-library `unittest` runner and place isolated backend tests in `backend/tests/unit/`, with route/contract checks in `backend/tests/integration/`. Replace model inference, artifact access and external HTTP calls with controlled fixtures or test doubles. These tests run offline without a GPU, downloaded model weights or a separately running API server. Eighteen backend tests pass; [verification](reports/backend/README.md) also records real local HTTP parity against production artifacts.

- **Request validation:** accept supported text/input-type/model combinations; reject empty or whitespace-only text, oversized input, unsupported input types, unknown model IDs and malformed fields according to the API contract. Test boundary lengths.
- **Inference orchestration:** pass validated input and options to the correct preprocessing/model adapter; map model class indices to the documented labels; return the selected model version, input type, evaluation status and experimental/length warnings. Exercise both accepted input types even when only one is evaluated.
- **Score handling:** distinguish calibrated/uncalibrated probabilities from decision scores; preserve unavailable scores as null; reject non-finite scores and out-of-range probability values. Verify calibration metadata matches the requested input type. Test uncertain-result thresholds at their boundaries only if implemented.
- **Explanation responses:** preserve signed contributions, validate offsets against the original text and handle overlapping spans, Unicode, missing explanations and truncated input without returning misleading highlights.
- **Failure handling:** translate known model, artifact and upstream failures into the documented service errors; avoid exposing stack traces, credentials or submitted article text. Test that unavailable models cannot produce a successful prediction response.
- **Result policy:** both classes return the fixed verification recommendation. Displayed prediction and returned class probability agree; experimental coverage never implies an abstention or quality approval.
- **Configuration and readiness:** validate required settings and model-manifest compatibility; report readiness only when required inference resources are available. Use temporary files for artifact-related cases.
- **Optional URL extraction:** when implemented, test URL/address validation, redirect checks, size limits and timeout handling using mocked DNS/HTTP responses; include private, loopback and link-local destinations.

### ML unit tests

Use the existing standard-library `unittest` runner and place tests in `research/tests/unit/`. Use tiny synthetic datasets, fixed seeds and lightweight local estimators or model/tokenizer stubs. These tests verify data and algorithm behaviour; they do not establish real-world model quality.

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
python -m unittest discover -s backend/tests -v
python -m unittest discover -s research/tests/unit -v
```

Document the required environment/dependencies for each command. Unit-test failures block completion of the affected milestone. Add regression cases for fixed defects and cover meaningful normal, boundary and failure behaviour; avoid tests that merely repeat implementation details.

Keep HTTP route/status/response-contract checks, application startup with real artifacts, and real model save/load workflows in separate integration tests. Web/extension user journeys belong in end-to-end tests. Real-dataset accuracy, generalisation, calibration quality and latency belong in reproducible model evaluation, not unit-test assertions. Link frontend unit-test requirements to [Frontend Design](FRONTEND_DESIGN.md).

### Acceptance criteria

-   Relevant backend and ML unit tests pass, with commands and results recorded at each implementation completion gate.
-   Dataset preparation and training can be rerun from documented commands and fixed configurations.
-   No known duplicate or verdict leakage across evaluation splits.
-   A majority baseline and TF-IDF + logistic regression are evaluated on the same frozen test split. Optional additional models use the same compatible protocol; no transformer is required solely to produce the agreed output.
-   Metrics, calibration status, limitations and model versions are recorded separately for articles and short claims; any unevaluated type is explicitly experimental. Article-level evaluation is required to complete the primary research target, even if a claim-only baseline unblocks the web demo.
-   The web result contains both-class display mapping, honest confidence labelling, actual local feature contributions and the fixed verification recommendation. If the secondary extension is implemented, both clients produce the same prediction for identical text, input type and model version (within documented numerical tolerance).
-   Empty input, network failure, technically unsupported configurations and oversized text have understandable error states. Unevaluated claims/articles remain accepted within model limits and receive experimental warnings.
-   If implemented, the extension sends text only after user action; no unnecessary permissions or persistent browsing logs.
-   Results clearly distinguish model prediction from verified fact; no automatic accusation or takedown.
-   Website works on desktop and mobile; if implemented, the extension is tested on representative supported desktop news pages and selection fallback.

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
4.  Implement Phase 1, then the majority and TF-IDF + logistic regression baselines, separate calibration assessment and linear feature contributions with reproducible splits and metrics. Prioritise article data; use claim data to unblock an initial baseline only with the evaluation limits documented.
5.  Save the model/vectoriser together with a manifest. Agree the shared API schema, then implement the inference endpoint and tests.
6.  Build a minimal web client accepting claims and articles against the real endpoint. Follow the worktree guidance for concurrent work. Mock responses are acceptable only for UI development and must be clearly labelled.
7.  Stop at each completion gate, report changed files, commands, test results, blockers and next steps. Do not implement every phase in one unreviewed change.

Suggested prompt for Codex:

> Read PROJECT_PLAN.md and inspect the current repository. Treat the document as the proposed project direction, not permission to overwrite existing work. Identify the current implementation state and propose the smallest next milestone. Start with reproducible dataset preparation and the TF-IDF baseline if they do not exist. Explain file changes, run available tests, and document blockers. Do not fabricate datasets, evaluation metrics or model predictions. Prioritise the NLP research and shared backend before the browser extension.

## 15. Open decisions

-   Short-claim evaluation dataset and transfer/generalisation studies. The article baseline is already frozen on ISOT body text with real/fake labels; articles remain the primary research target and claims remain experimental.
-   Official milestone deadlines, weekly time budget and supervisor-required deliverables, including whether an additional model comparison or extension is academically required.
-   Public deployment capacity and any future model revision. The implemented local service has configurable 100,000-character/1 MiB caps, 30-second timeout, 60 attempts/minute per peer and one active inference. These are operational defaults, not measured scientific input limits. The selected TF-IDF + logistic regression model, label mapping, features and sigmoid calibration are frozen; changes require a new recorded experiment and independent evaluation, without tuning on the observed test set.
-   Actual hardware/RAM and any external-compute budget; optional transformer feasibility. Hosting provider and domain are deferred until needed.
-   Whether optional URL extraction or Google News integration is worth the additional effort.

The original blueprint preceded implementation. Dataset preparation, baselines, calibration, frozen test evaluation, local explanations, the FastAPI backend and the connected web client are implemented. See the README and linked verification reports for evidence. Public deployment and the extension remain future work.
