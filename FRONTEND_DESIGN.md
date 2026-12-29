# NewsLens — Frontend Design Specification

**Project:** NTU FYP — Fake News Detection using NLP

**Status:** Revision 3 — Backend-aligned frontend implementation specification

**Audience:** Codex and project developers

## 1. Purpose and scope

Build a responsive web application and Chrome extension that expose a shared NLP classifier, starting with TF-IDF and n-grams and allowing later transformer comparison. Accept short claims and complete articles through the same text-input flow and shared API, with articles as the primary research target. Evaluate and disclose performance separately for each input type; accepting text does not establish validated performance on it. The interface must help users understand the predicted class, model score, and contributing features without implying that linguistic classification independently verifies facts.

The [web client](frontend/README.md) connects to the [FastAPI service](docs/api.md) and frozen article model. This revision specifies the web MVP and a later extension. Use the [OpenAPI snapshot](docs/openapi.json) for the wire format and the [project plan](PROJECT_PLAN.md#8-shared-api-contract-implemented-core) for scope. No backend label or model changes are needed.

## 2. Instructions for Codex

- Inspect the repository, existing frontend, backend endpoints, model artifacts and tests before editing. Preserve working functionality and existing conventions where compatible.
- Implement the web experience first, then reuse components in the extension. Do not rebuild the backend solely to fit this document.
- Use real API responses for production results. Clearly label any development fixtures or sample metrics as illustrative.
- Do not add an LLM dependency, authentication, database, paid API, fact-checking service or analytics tracker unless separately requested or already required by the project.
- Report changed files, test results, unresolved dependencies and deviations from this specification.

## 3. Visual design system

A clean, editorial, professional interface with white surfaces, restrained navy accents, readable article typography and subtle borders. Avoid gradients, glassmorphism, decorative charts, excessive animation and generic chatbot layouts.

| Token | Value | Usage |
|---|---|---|
| Primary | `#102547` | Primary actions |
| Accent | `#204CA3` | Editorial emphasis, active navigation, comparison bars |
| Background | `#FAFAF9` | Page canvas |
| Surface | `#FFFFFF` | Editor and panels |
| Text | `#101E36` | Primary text |
| Secondary text | `#505969` | Supporting copy |
| Border | `#DFE2E7` | Decorative separators |
| Warning accent | `#B45309` | Contribution bars |
| Warning text | `#994309` | Readable warning text |
| Positive | `#047857` / `#04674E` | Reliable-news-like bars and text |
| Focus | `#2563EB` | Visible keyboard focus |

- Bundle Newsreader and Inter locally. Use Newsreader for the wordmark, main headings and submitted text (18px at 1.75 line height). Use Inter for controls, navigation and supporting copy.
- The home headline scales from 32px to 66px. Other page headings use up to 42px on desktop and 36px on mobile.
- Use 16px panel corners and 10px control corners. Maximum content width is 1280px with an 820px homepage editor.
- Default light theme. Dark mode is optional later.
- Icons: Lucide, normally 16–20px; decorative icons hidden from assistive technology.
- Use minimal shadows and transitions (approximately 150ms); honour reduced-motion preferences.
- Verify WCAG 2.2 AA contrast for actual colour combinations; never communicate classification solely by colour.

## 4. Information architecture

| Route | Purpose | Priority |
|---|---|---|
| `/` | Article submission | Essential |
| `/analysis` | Analysis report | Essential |
| `/methodology` | NLP pipeline and limitations | Essential |
| `/performance` | Actual model evaluation | Essential |
| `/extension` | Extension description and installation | Secondary |
| `*` | Page not found with a link to Analyse | Essential |

Header: brand/logo on left; Analyse, Methodology, Model performance and Extension links on right. Use one RootLayout for all website routes: header, main content, footer. The header uses a centred max-width 1280px container, 4vw desktop / 16px mobile gutters, and aligned navigation. The Extension link belongs with the other secondary navigation links, not as a floating button or standalone card on the analysis page. Collapse navigation into an accessible mobile menu; mark the current route with aria-current. The website /extension route is an informational page only, not an embedded browser side panel. Footer: project information, limitations and privacy notice. Do not invent contact details or affiliations.

### 4.1 Navigation, identity and state

Use a text wordmark “NewsLens” linking home, a shared local document-and-lens SVG for the logo and favicon and page titles such as “Analyse | NewsLens”. Use React Router browser routes. Keep Analyse active on `/analysis`. Close the mobile menu on selection or Escape and return focus to its trigger on dismissal. Unknown paths show “Page not found” inside RootLayout. Never echo the path.

Mount a React Context provider with `useReducer` above the route outlet. Hold one editable draft, its input type, example flag, request state and at most one successful pair of submitted text and validated response in memory. The form hook owns cancellation and request IDs. Keep article content out of URLs, browser history state, persistent storage and logs.

| Event | Behaviour |
|---|---|
| Successful submission | Save the exact submitted snapshot with its result, navigate to `/analysis` and focus the result heading. |
| Edit text or browser Back to form | Restore the draft and type. Focus the textarea on explicit Edit. Invalidate the old report on any edit, type change or new submission. |
| New analysis | Confirm before clearing the submitted text and report. On confirmation, reset to Article and focus the empty input on home. Cancelling preserves the current report. |
| Visit another page | Cancel pending analysis on leaving the form. Keep the current draft and valid report in memory for return navigation. |
| Refresh, direct link or Forward to `/analysis` without a valid pair | Replace the route with `/`, announce “Submit text to see an analysis” once and never resubmit automatically. |

## 5. Homepage

Use the headline “Read between the lines.” with an italic blue phrase and a fine curved underline. Follow with “Analyse news articles and discover the language patterns behind each prediction.”

Place the editor in the same centred column. Use a single writing surface with a segmented Article / Claim control and a sample action in the top toolbar. Start claims with a shorter field and let the editor grow within the viewport where supported. Keep a visually hidden label “Claim or article text” for the multiline textarea and a visible prompt specific to the mode. The bottom toolbar pairs a character count with a right-aligned “Analyse text” action that spans the available width on small phones.

Keep validation and request feedback within the editor. Do not render an idle status card, global API health badge, extension promotion or floating notification beside the form. Default to Article and preserve the draft when switching modes, validating, failing or retrying. Send the explicit `input_type` without guessing from text length. Use section 10 for validation. Hide URL mode in v1. If extraction is added later, keep separate drafts and require review in Article mode before sending.

Show the transmission and history disclosure, a privacy link and “Evaluated on English articles only. Predictions cannot verify facts.” before submission. When Claim is selected, show “Experimental. Short claims have not been evaluated.” beside the choice. Ctrl+Enter or Cmd+Enter in the editor uses the same submission and validation path as the primary button.

### 5.1 Editable examples

“Load sample” inserts the example for the current mode without submitting. Confirm before replacing a nonempty draft. Label it “Synthetic example” and remove the label on manual edits. Never attach a preset prediction or ground-truth label.

- **Article** — “The town library announced longer opening hours on Saturday. Staff said the pilot will run for six weeks. The library will review visitor numbers before deciding whether to keep the new schedule.”
- **Claim** — “The town library will open earlier on Saturdays.”

## 6. Results page — primary FYP demonstration

On desktop, keep articles in a sticky, independently scrollable panel beside the summary and explanations. For claims, show the submitted text across the workspace above the summary and explanation. Keep Edit text and New analysis available in both modes.

On mobile, lead with the summary in a single column. Use sticky shortcuts for Summary, Article or Claim, Explanation and Details, and indicate the current section. Offer a full-screen reader when the preview is clipped. Remember the reading position while the report is mounted. Selecting a phrase opens its verified matches in the reader. Back to explanation or Escape restores focus to that phrase.

```text
+------------------------------------------------------------------+
| NewsLens / Analysis                  Edit text   New analysis    |
+-----------------------------------+------------------------------+
| SUBMITTED TEXT                    | MODEL CLASSIFICATION         |
| Article                           | Potentially misleading       |
|                                   | Model confidence [example]   |
| Original text with highlighted    | [probability bar]            |
| contributing words and phrases.   | Further verification required|
|                                   |------------------------------|
| Select a feature to locate it.    | What influenced the model?   |
|                                   | phrase A     + contribution  |
|                                   | phrase B     - contribution  |
|                                   | Model details [expand]       |
| Highlight legend                  | Limitations                  |
+-----------------------------------+------------------------------+
```

### 6.1 Prediction summary

Render the validated API `display_label` consistently in both clients, including accessible names, legends and feature directions. Keep raw class identifiers in the data layer. Limit raw labels in the website to explicitly identified dataset documentation.

| API `prediction` and `score.class` | Visible label | Meaning |
|---|---|---|
| `real` | Likely reliable | Resembles articles in the dataset’s real class. |
| `fake` | Potentially misleading | Resembles articles in the dataset’s fake class. |

Every result includes the prediction, typed probability, feature explanation or explicit unavailable state, and the exact API recommendation **Further verification required**. Keep the recommendation and “Text patterns cannot establish factual accuracy” visible for both classes. Provide a brief next step such as checking the original source and independent reporting.

| Input | Coverage | Required `score.type` | Display |
|---|---|---|---|
| Article | `evaluated` | `calibrated_probability` | Model confidence, with “Calibrated on historical ISOT articles” |
| Claim | `experimental` | `uncalibrated_probability` | Uncalibrated model probability, with “Experimental. Claim performance and calibration have not been evaluated.” |

Format `score.value` directly as a percentage of the displayed class using `Intl.NumberFormat` with up to one decimal place. Never invert it for `real`. Avoid rounding a value below one to apparent certainty by displaying “>99.9%” where necessary. Label any probability bar with the same accessible text. The percentage describes model classification, never factual accuracy. There is no abstention threshold.

Label the result “Article · Model prediction” or “Claim · Experimental”. Keep the calibration or experimental coverage text visible beside the score. Use “How to interpret this score” for the longer explanation. Render all distinct API `warnings` as escaped text near the relevant section, keeping experimental warnings visible outside collapsed details. The API requires a valid score. Reject a missing or inconsistent score as a malformed response.

When the API explicitly reports `no_matching_features` or `no_nonzero_contributions`, lead with “Insufficient textual evidence”. Explain the specific reason, suggest a complete English article and show the returned label and percentage as secondary information without a prominent probability bar. Explain the baseline score under “How to interpret this score”. A missing explanation alone does not establish either condition.

### 6.2 Explainability

Show actual local contributions, not just generic suspicious-word lists. For a compatible binary linear classifier, local contributions may be computed as TF-IDF feature values multiplied by class-oriented coefficients; verify class ordering and model formulation. Other model types require a suitable explanation method. Global feature importance is not an individual prediction explanation.

For the core TF-IDF/logistic-regression model, initially show up to five nonzero contributions toward the displayed class and up to five opposing contributions. Explain that they relate to the underlying decision score, not percentages of calibrated confidence. Preserve actual signs and class orientation even if calibration changes the final class. The completed core result must include faithful contributions for ordinary inputs; show an explicit empty/unavailable explanation when no learned features match or an explanation fails. Inline highlights remain optional.

Display ranked positive and negative contributions with a clear legend identifying which class each supports. Use a signed horizontal bar chart centred at zero when comparable signed values exist. Label numeric units and method. Feature selection should locate matching text where possible; preserve the original article. Use validated character offsets or a tested mapping from preprocessing to original text. If mapping is unreliable, show feature chips without inline highlights. Handle overlapping n-grams deterministically, and never inject article text as raw HTML.

Use “Score toward” before each class label in the highlight legend. Explain next to the submitted text that highlights show the model’s score influences and that verifying a claim requires evidence from sources. The feature panel explains that common words can influence the score and that repeated occurrences share one document-level contribution.

The implemented Python contract is documented in [docs/explanations.md](docs/explanations.md). Bars use `explanation.features` once per feature: positive raises the raw fake-class score, negative raises the raw real-class score, while `relation_to_prediction` identifies support/opposition for the final calibrated class. Contributions are raw log-odds terms, not calibrated confidence percentages. Repeated highlight rows reference the same document feature total and must not be summed. Code-point offsets require conversion for JavaScript UTF-16 indexing; unavailable mappings must fall back to the feature list. Keep the intercept and omitted-feature totals in technical details.

### 6.3 Explanation states and text navigation

| API condition | Presentation |
|---|---|
| `explanation: null` | “Feature explanation unavailable.” Keep the valid summary and recommendation. |
| `no_matching_features` | “No learned words or phrases matched this text.” Omit bars. |
| `no_nonzero_contributions` | “Matched features had no nonzero contribution.” Omit bars. |
| `available` | Preserve the returned ranking within supporting and opposing groups. Render only populated groups with signed numeric labels and a common symmetric scale. |
| Mapping unavailable or span verification fails | Keep the ranked list and plain original text. Explain that exact locations are unavailable and disable location actions. |

Only use `offset_mapping === "verified"` for navigation. Build a code-point-to-UTF-16 boundary table once per submitted snapshot. Check integer bounds, exclusive ends and exact substring equality for occurrences and highlights. Render the API’s ordered, nonoverlapping `highlights` as escaped text segments with preserved whitespace. Adjacent spans are valid. Never guess matches or resolve overlaps again. For a selected feature, use its verified `occurrences` to locate matches even if omitted from the default highlights. Offer keyboard-accessible previous/next controls and announce the current match count. Allow readers to filter the verified highlights by class direction or hide them. Hovering or focusing a phrase previews its visible marks. Selecting a phrase temporarily shows a single occurrence. Clearing the selection restores the previous filter and focus.

Use segmented highlight controls on desktop and a compact selector on mobile. Match the legend to the filter and hide it when highlights are off. Explain log-odds beside each group of phrases. Put the contribution calculation in an expandable section.

Group model settings and calibration information in Model details. Keep exact values and identifiers in Advanced diagnostics, including model and explanation versions, score type, method, units, intercept, omitted contribution sum and raw decision score. Never substitute a diagnostic probability from `details` for the displayed score.

## 7. Methodology and model performance

### 7.1 Methodology page

Use a single readable column with a short introduction, a numbered pipeline, a dataset and evaluation section, limitations and a link to Performance. Show the pipeline horizontally when space permits and vertically on mobile. Keep its ordered text accessible without diagrams.

1. English article body only. Explain dataset labels and lexical duplicate grouping using the [dataset card](docs/dataset-card.md).
2. Word unigrams and bigrams weighted by TF-IDF fitted on training data.
3. Logistic regression selected on validation data, followed by sigmoid calibration on a separate split.
4. Predicted class, probability and local linear contributions. Explain the distinction between raw feature effects and calibrated output using the [explanation guide](docs/explanations.md).

Describe the frozen held-out test, source/style bias, limited transfer to unfamiliar sources and experimental claims. Use the [model card](docs/model-card.md) for configuration and split counts. Keep this page available when inference is offline. The pipeline example opens the editable article sample and waits for explicit submission. Show a worked contribution only when the current report contains a feature returned by the API for the exact article sample.

### 7.2 Performance page

Use a versioned static summary prepared at build time from [test metrics](reports/metrics/isot-test-v1/test_metrics.json) and checked against the [frozen comparison](reports/metrics/isot-test-v1/comparison.md). Allowlist aggregate fields only. Do not ship individual predictions, datasets, model weights or the whole reports tree. There is no metrics API.

- Lead with the held-out split and `test_records`. Group the model version `isot-tfidf-lr-sigmoid-v1`, dataset `isot-article-v1` and run `isot-test-v1` under Evaluation details. Label historical coverage prominently.
- Show accuracy, macro F1 and Brier score from `results.calibrated` in three columns that stack on mobile. Format accuracy as a percentage and explain that lower Brier scores indicate better probability estimates.
- Provide metric definitions on demand. Allow switching the confusion matrix between counts and percentages within each actual label row. Show the change after calibration for the selected comparison metric.
- Follow with an accessible 2×2 table from `confusion_matrix_real_fake`. Rows are actual dataset labels, columns are predicted labels, both in `real`, `fake` order. Document the positive class `fake` (1) and use the display mapping for predictions. Include counts and totals. Shade cells by row share, distinguishing agreement from disagreement. Selecting a prediction count by pointer or keyboard explains its share of the actual label row.
- Compare `majority`, `uncalibrated` and `calibrated` in a compact table with zero-to-one comparison bars on desktop. Offer all metrics or a single metric with its before and after calibration values. Identify the served model. Explain that improved aggregate calibration can coexist with high-confidence mistakes. Keep [validation](reports/metrics/isot-baselines-v1/comparison.md) and [calibration](reports/metrics/isot-calibration-v1/comparison.md) evidence separately labelled if included. Provide a table for every chart.
- End with “Short claims — Not evaluated / experimental”. Never combine article and claim metrics. If the static summary is missing or invalid, show “Evaluation data unavailable”. If the catalogue version differs, identify the report as historical and do not attribute it to the active service.

## 8. Chrome extension

Use Manifest V3 and a Chrome side panel to keep the article visible. Reuse the web app's typography, palette, prediction card, score explanation and feature chips.

```text
+-----------------------------+
| NewsLens                    |
| Current article             |
| Article title / domain      |
| Extracted text preview      |
| [Analyse this article]      |
| --------------------------- |
| Prediction summary          |
| Score + interpretation      |
| Top contributing features   |
| [Open full analysis]        |
| Classification limitations  |
+-----------------------------+
```

Extract article content only after user initiation; request minimal necessary permissions, using activeTab where feasible and narrowly scoped backend host permissions. Use an appropriate extraction method and provide a manual text fallback on restricted pages, paywalls or extraction failure. Do not bypass access controls. Show which content will be submitted. Reset or clearly mark stale results when navigating to another article; prevent old asynchronous responses from overriding the current article. The full-report action must use a secure handoff (e.g. an explicitly supported opaque result ID), not raw article text in query parameters. If no secure handoff exists, provide an explicit copy/open workflow or defer the action.

Full-page extraction uses `input_type: "article"`. Selected or manually pasted text can be a claim or an article/excerpt; let the user confirm the input type. Do not copy an article label or its evaluation status onto a selected sentence. Apply the same experimental-input warnings as the website.

### 8.1 Independent extension shell and visual placement

The actual extension is a separately built application, not a route inside the website. Its compact header contains the brand and, only if needed, a settings action. No website navigation, footer, hero, promotional cards or full performance dashboard. Use a single column, 12–16px padding, 12–16px vertical gaps, flexible widths and no horizontal scroll. Test at 320, 360 and 480 CSS pixels; do not force a fixed side-panel width. Long article titles, URLs and features wrap safely.

Order: compact header → current article preview (or manual input) → primary Analyse action → contextual feedback → result summary when available → top contributing features → full-report action (if supported) → concise model limitation. Before analysis, omit the result block entirely. Show extraction failures directly beneath the preview with the paste-text fallback. Loading feedback belongs in the action and an accessible status announcement; analysis failures belong adjacent to that action. Do not display a persistent “Ready” card. Use shared prediction and feedback components with compact variants rather than copying the website layout.

### 8.2 Website extension page

Use RootLayout with a short introduction, release status, preview of the user-initiated extraction and submission flow, permissions summary and a link back to Analyse. Before release, show “Coming later” and omit install controls. Label any illustrative preview. Once an unpacked build exists, provide tested developer installation steps and the exact build path. Only show a store install link after a distribution URL is verified.

## 9. Technology and repository structure

For the new workspace use pnpm, React, strict TypeScript, Vite, React Router, Tailwind CSS, shadcn/ui primitives as needed, Lucide React, native Fetch with AbortController and Zod runtime validation. Use Vitest, React Testing Library and Playwright. Prefer accessible HTML tables for metrics. Add Recharts only if a chart improves interpretation. Pin compatible Node and pnpm versions at setup and commit the lockfile. The tree is the target as features become useful.

```text
frontend/
├── package.json                 # workspace scripts and package manager declaration
├── pnpm-workspace.yaml          # workspace package globs
├── pnpm-lock.yaml               # generated by package manager
├── tsconfig.base.json
├── apps/
│   ├── web/
│   │   ├── package.json
│   │   ├── tsconfig.json
│   │   ├── vite.config.ts
│   │   ├── index.html
│   │   └── src/
│   │       ├── main.tsx
│   │       ├── App.tsx           # routes, not local request banners
│   │       ├── layouts/
│   │       │   ├── RootLayout.tsx
│   │       │   └── AnalysisLayout.tsx
│   │       ├── pages/
│   │       │   ├── AnalyzePage.tsx
│   │       │   ├── ResultsPage.tsx
│   │       │   ├── MethodologyPage.tsx
│   │       │   ├── PerformancePage.tsx
│   │       │   ├── ExtensionPage.tsx
│   │       │   └── NotFoundPage.tsx
│   │       ├── components/
│   │       │   ├── Header.tsx
│   │       │   └── Footer.tsx
│   │       ├── features/
│   │       │   └── article-input/
│   │       │       ├── ArticleInput.tsx
│   │       │       └── AnalysisForm.tsx
│   │       ├── hooks/
│   │       │   └── useAnalysis.ts
│   │       └── styles/
│   │           └── app.css      # imports shared theme
│   └── extension/
│       ├── package.json
│       ├── tsconfig.json
│       ├── vite.config.ts
│       ├── sidepanel.html
│       ├── public/
│       │   └── manifest.json
│       └── src/
│           ├── sidepanel/
│           │   ├── main.tsx
│           │   ├── App.tsx
│           │   ├── SidePanelLayout.tsx
│           │   └── CurrentArticle.tsx
│           ├── content/
│           │   └── extractArticle.ts
│           ├── background/
│           │   └── serviceWorker.ts
│           └── styles/
│               └── app.css      # imports shared theme
└── packages/
    ├── ui/
    │   ├── package.json
    │   └── src/
    │       ├── index.ts
    │       ├── primitives/     # Button, Card, Textarea, Tabs
    │       └── feedback/       # StatusMessage, LoadingState, EmptyState
    ├── analysis/
    │   ├── package.json
    │   └── src/
    │       ├── index.ts
    │       ├── PredictionCard.tsx
    │       ├── ScoreDisplay.tsx
    │       ├── FeatureList.tsx
    │       ├── ArticleHighlighter.tsx
    │       └── ModelDisclaimer.tsx
    ├── api-client/
    │   ├── package.json
    │   └── src/                # typed client, runtime response validation
    ├── types/
    │   ├── package.json
    │   └── src/                # shared request/response types
    └── design-tokens/
        ├── package.json
        └── src/
            ├── tokens.css
            └── theme.css
```

### 9.1 Ownership and dependency rules

| Layer | Responsibility |
|---|---|
| Web app | Routing, website shell, input form, page orchestration |
| Extension app | Browser permissions, extraction, messaging, compact shell |
| Shared UI | Generic primitives and contextual feedback; no NLP or browser logic |
| Shared analysis | Prediction presentation and explanation; no routing or browser APIs |
| API client | Transport, response validation, typed errors; no rendering |
| Types | Domain contracts; no UI dependencies |
| Design tokens | Shared colours, spacing, typography and theme |

Apps consume packages; packages must never import from apps. Shared analysis may depend on UI, types and tokens; API client depends on types, not UI. Keep Chrome APIs inside the extension. Both apps import the same theme and use compact/default variants when appropriate. Keep request lifecycle in the owning feature or a shared hook only if duplication warrants it. StatusMessage is a generic feedback primitive; its parent determines placement. Model classification belongs to PredictionCard, not StatusMessage.

### 9.2 Build and configuration requirements

Each package declares its dependencies, exports and TypeScript configuration as needed. Configure shared package resolution and Tailwind source discovery for the installed Tailwind version so shared components are styled in both builds. Keep global CSS imports explicit and avoid duplicate resets. Root scripts should support web development, web build, extension build, type checking, linting and tests; document exact commands in the README.

The web build produces an independently deployable site. The extension build produces a separate unpacked Manifest V3 directory with manifest.json at its root, sidepanel.html, service worker and any required content scripts. Explicitly configure build entry points and ensure manifest paths match emitted files; a default single-page Vite build is insufficient. Bundle extension code locally, obey extension CSP and avoid remote executable code. Verify by loading the built directory in Chrome and testing extraction, messaging and the panel. Never deploy extension artifacts into website routes as a substitute for an extension build.

This is the preferred target architecture, not a mandate to migrate a working repository blindly. Inspect current code first, retain compatible structure and document mappings/deviations. Do not create empty packages or rewrite functional code solely for visual conformity. Do not add a backend or model dependency for presentation-only changes.

### 9.3 Local development and deployment

From the repository root follow [backend setup](backend/README.md) and run `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers`. The frozen artifacts must already be available for inference.

Define these **planned** commands in `frontend/package.json` and document them in [frontend/README.md](frontend/README.md) when implemented. Run from `frontend/`.

| Command | Expected purpose |
|---|---|
| `pnpm install` | Install workspace dependencies. Use `--frozen-lockfile` in CI after setup. |
| `pnpm dev` | Start web on `http://localhost:5173` with strict port selection. |
| `pnpm typecheck`, `pnpm lint`, `pnpm test` | Check all implemented workspace packages and run unit/component tests once. |
| `pnpm build`, `pnpm preview` | Build `apps/web/dist/` and serve it locally on port 5173 after stopping dev. |
| `pnpm test:e2e` | Run Playwright web journeys. Document the real API test prerequisites separately. |
| `pnpm build:extension` | Later milestone only. Emit a separate unpacked `apps/extension/dist/`. |

Set `VITE_API_BASE_URL=http://127.0.0.1:8000` in `frontend/apps/web/.env.local` for local development. Provide a secret-free example at setup. Validate the base URL before requests. Vite client variables are public. Local CORS accepts `http://localhost:5173` and `http://127.0.0.1:5173`. Configure exact additional origins with `NEWSLENS_CORS_ORIGINS` when needed.

For a future deployment, set the HTTPS API URL at build time, allow the exact site origin and publish only the web output. Rewrite website navigation requests to `index.html` for deep links while preserving static asset and API responses. Check direct loads, refresh, unknown routes, CORS and real submission on the target host. Public hosting and capacity planning remain deferred.

## 10. Implemented API contract

Use the [HTTP documentation](docs/api.md), [generated OpenAPI](docs/openapi.json) and [schema invariants](backend/app/schemas.py). Keep one shared runtime schema per payload and infer TypeScript types from it. Check against the OpenAPI snapshot in contract tests. Keep cross-field checks that JSON Schema alone cannot express. Never invent a second wire format.

| Route | Client behaviour |
|---|---|
| `GET /health` | Optional diagnostics only. Do not poll or gate every submission on a separate health request. |
| `GET /v1/models` | Load once per session in memory, resolve `default_model` against `models[].id` and verify coverage, labels, versions and limits. On failure keep editing available, show an inline retry and wait for valid metadata before submitting. |
| `POST /v1/analyze` | Send JSON only after explicit submission. Paths have no `/api` prefix or trailing slash. |

Only `isot-tfidf-lr-sigmoid-v1` is served. Use its `default` alias without a model picker. Accept both `article` and `claim`. Check `input_coverage` for each mode. Do not restrict submission to `evaluated_input_types`.

### 10.1 Request and limits

```json
{"text":"The committee published a report.","input_type":"article","model":"default","include_explanation":true}
```

- Reject empty, whitespace-only and unpaired-surrogate input. Check whitespace without modifying the submitted string. Preserve case, punctuation, newlines and leading/trailing spaces exactly as held in the textarea.
- Count Unicode code points using `Array.from(text).length` against `input_limits.max_text_characters` (default 100,000). Avoid native `maxlength` truncation because UTF-16 units differ. Show the current count and article word count. Expose the limit to assistive technology and in the count tooltip, then display it inline from 90% of capacity.
- Serialize once with `JSON.stringify`. Check `new TextEncoder().encode(body).byteLength` against `input_limits.max_request_bytes` (default 1,048,576), including escaping and JSON overhead. Send those same contents with `Content-Type: application/json`. Never truncate automatically. The server enforces both limits independently.

### 10.2 Response validation

All `AnalyzeResponse` fields are required. Only `explanation` may be null. Validate the full nested schemas in OpenAPI, including the following invariants.

| Fields | Checks |
|---|---|
| `prediction`, `display_label`, `score` | Require section 6.1 mapping, finite `value` from 0 through 1, matching `class` and the input-specific `type`. |
| `input_type`, `evaluation_status`, `model_version` | Match the submitted snapshot and catalogue coverage/version. |
| `recommendation`, `warnings` | Require the exact fixed recommendation and an array of strings. |
| `explanation_version`, `explanation` | Expect `linear-local-v1` and, when present, `linear_local_contribution` with status, `reference_class` of `fake`, `units` of `pre_calibration_log_odds`, `sign_convention`, `features`, `highlights`, `offsets`, `offset_mapping`, `highlight_contribution_scope` and `details`. |
| Nested explanation data | Validate `Feature`, `Occurrence`, `Highlight` and `ExplanationDetails` in full. Keep nullable occurrence counts distinct from zero. Follow section 6.3 for display safety. |

Reject unknown labels, missing required data or inconsistent metadata without showing a verdict. Preserve the draft, offer to refresh metadata and require explicit resubmission. Never render raw server responses.

### 10.3 Request lifecycle and recovery

Use one AbortController per request and a monotonically increasing request ID. On edits, mode changes, navigation or reset, abort and invalidate in-flight work. Only the current request may change loading, error or result state. Ignore intentional cancellations. Use a 35-second client timeout for analysis to allow the default 30-second server timeout to respond. Cancellation may leave the server’s single inference slot busy. The default quota is 60 attempts per minute per client, including invalid attempts. Never retry automatically.

Parse `error.code`, `error.message` and optional nullable `error.field`. Map known codes to local guidance. Associate field errors with their input and keep operational errors beside the action. Preserve the draft in every failure state.

| HTTP and code | Guidance and action |
|---|---|
| 413 `text_too_long` | Show the character limit and ask the user to shorten the text. |
| 413 `request_too_large` | Explain the encoded request exceeds the byte limit. Ask for a shorter submission. |
| 422 `invalid_input` | Focus the affected control and explain the validation issue. |
| 422 `unknown_model` | Refresh the catalogue before allowing another attempt. |
| 400 `invalid_request`, 415 `unsupported_media_type`, 422 `invalid_json` | “The service could not read this request.” Offer reload after warning that it clears the draft. Check client compatibility. |
| 404 `not_found`, 405 `method_not_allowed` | “Analysis endpoint unavailable.” Check API base URL, route and method during setup. |
| 429 `rate_limited`, 503 `service_busy` | Distinguish quota from busy state. Respect valid `Retry-After` seconds, disabling retry until elapsed. Otherwise offer a manual retry after a short wait. |
| 503 `model_unavailable` | “The model is unavailable.” Offer a manual catalogue refresh and retry once ready. |
| 504 `inference_timeout` or client timeout | “Analysis timed out.” Offer a later retry and explain the prior request may still be running. |
| 500 `internal_error`, unknown status or malformed response | “Analysis could not be completed.” Offer manual retry without exposing server internals. |
| Network failure or blocked browser request | “Cannot reach the analysis service.” Suggest checking connectivity and retrying. Do not assume a specific CORS cause. |

## 11. UI states and accessibility

| State | Placement and behaviour |
|---|---|
| Empty / idle | Form placeholder and example action; no visible status banner or result card |
| Invalid | Directly below affected input, before the submit action; preserve draft |
| Loading | Spinner and “Analysing text…” inside submit button; prevent duplicate requests; announce status politely |
| Success | Render actual result and move focus to its heading on navigation; no redundant permanent success banner |
| Partial result | Keep a valid prediction and required score when explanations or locations are unavailable |
| Network / server error | Inside owning form, adjacent to submit action; actionable retry and preserve input |
| Stale | Inside result workspace; clear or explicitly label outdated result |
| Unsupported URL/page | Inside affected input or extension preview; offer paste-text fallback |
| Backend unavailable | Contextual error within analysis form or extension action area, not a permanent site-wide health badge |
| Model classification | PredictionCard only; distinguish model output from operational status |
| Model limitation | Below prediction/details, not a floating warning |

### 11.1 Component placement and state ownership

```text
RootLayout (website only)
  Header
  main / route outlet
    AnalyzePage
      Hero
      AnalysisForm
        Input mode tabs (only supported modes)
        ArticleInput + character count
        Inline validation message (conditional)
        Request error (conditional)
        SubmitButton (loading state)
        Accessible live region
      Concise limitations / privacy disclosure
  Footer
```

The extension has its own SidePanelLayout and owns extraction and analysis feedback within the relevant section. Do not mount a permanently visible StatusMessage at App.tsx or RootLayout.tsx. A reusable feedback component accepts a severity, message and optional action; it does not decide global layout, infer classifier outcomes, or render an empty card. Use compact inline text for routine feedback, a restrained bordered callout only for actionable errors, and no fixed or absolute positioning for form messages. Keep messages aligned to the form width and allow wrapping. A persistent visually hidden live region can announce updates without occupying layout space; avoid duplicate announcements. Associate validation with aria-describedby and aria-invalid, use role=status for non-urgent updates and role=alert sparingly for urgent errors. Do not make routine feedback a toast-only experience. Reserve global banners for genuine application-wide conditions, if any.

Use semantic HTML, landmarks, heading hierarchy, keyboard-operable tabs, visible focus, labelled controls and live regions for status messages. Ensure no horizontal scrolling at 320px viewport width; test around 375px, 768px, 1024px and 1440px. Use a single column below approximately 1024px for results; adapt based on actual content. Minimum practical touch target 44px. Do not rely on hover, colour or tooltip-only instructions. Test zoom to 200%, reduced motion, long article content, long feature names and keyboard-only navigation.

## 12. Privacy and security

Render article content as escaped text, not HTML. Never expose credentials or model service secrets. Keep drafts and results in memory only. Do not persist history, collect analytics, log request bodies or send text to third parties. Disable recording of real submissions in test traces and screenshots. Use synthetic examples for verification. If URL fetching is implemented, the backend must validate protocols, redirects, private-network destinations and payload limits to mitigate SSRF and related risks. Do not claim these protections are implemented before testing.

## 13. Implementation milestones

1. Audit repository and API; establish design tokens, shared types and application shell.
2. Implement homepage and complete request lifecycle with actual backend integration.
3. Implement results workspace and verified model explanations; test responsive and accessible states.
4. Add methodology and performance pages using actual project results.
5. Implement extension extraction, side panel and shared API client; test permissions and navigation.
6. Deferred options include URL extraction, secure report handoff and dark mode. History is outside the current scope.

## 14. Acceptance criteria

Web/core result criteria apply to the current MVP. Extension-specific criteria apply when the secondary extension milestone is implemented; they do not block the core classifier/web milestone.

- [ ] Homepage matches the clean centred input-first layout and supports editable example text.
- [ ] Valid claims and articles can be submitted through the same form and real inference API; input type, evaluation status and experimental limitations are displayed accurately.
- [ ] Empty, invalid, loading, failure, retry, partial and stale states are handled without losing input.
- [ ] Desktop result view places original article beside analysis; mobile uses readable single-column layout.
- [ ] The four-part result includes the agreed prediction label, honestly labelled confidence/probability, actual feature contributions (or an explicit exceptional unavailable state) and “Further verification required” for both classes.
- [ ] Scores are correctly labelled; arbitrary values are not presented as factual probabilities.
- [ ] Feature explanations originate from the actual model and highlights map correctly or degrade gracefully.
- [ ] Methodology and performance pages contain actual configuration and evaluation data, or explicit unavailable states.
- [ ] Keyboard navigation, visible focus, contrast, live status announcements and responsive layouts are tested.
- [ ] Extension analyses user-selected article content, handles extraction failures and uses minimal permissions.
- [ ] Web and extension share core presentation, API types and design tokens where practical; neither imports the other app.
- [ ] Website Extension link is aligned with normal navigation; /extension is an informational route, not the actual side panel.
- [ ] Extension builds independently and loads in Chrome with valid manifest paths; no website header/footer or fixed-width overflow.
- [ ] Idle form and extension do not display permanent status cards; loading is integrated with the primary action, errors are contextual, classifications stay in prediction cards.
- [ ] Verify screenshots of idle, invalid, loading, error and success states on desktop/mobile and narrow extension widths; no overlapping elements or detached feedback.
- [ ] Build commands, package boundaries and any deviations from the target tree are documented.
- [ ] No raw article HTML injection, exposed secrets, fabricated metrics or unsupported privacy claims.
- [ ] Production build, type checking, linting and relevant unit/integration tests pass; remaining blockers documented.

### 14.1 Verification matrix

Target current stable Chrome, Edge, Firefox and Safari for the website, including mobile Safari and Chrome on Android. Automate Chromium, Firefox and WebKit with Playwright. Record actual browser versions, devices and any untested targets. Test the extension separately in desktop Chrome.

| Layer | Required cases |
|---|---|
| Vitest | Both class mappings, score formatting near 0 and 1, required score rejection, mismatched input/version, sign direction after calibration, repeated and overlapping features, emoji offsets, unavailable mappings and both empty statuses. |
| Contract and limits | Validate article and claim payloads against OpenAPI. Test whitespace, lone surrogates, exact and over-limit characters and bytes, escaped JSON, malformed payloads and every error group in section 10.3. |
| React Testing Library | Example replacement, keyboard navigation, focus, live feedback, no duplicate requests, edits during loading, out-of-order success and failure, retry delays, timeout, reset and escaped HTML. |
| Playwright | Submit both modes, edit and resubmit, Back/Forward, refresh and direct links, mobile menu, 404, offline static pages and responsive screenshots. Use controlled test responses for failure states. |
| Real API smoke | Submit synthetic article and claim text to the running service. Compare each rendered label, typed score, warning, feature direction and recommendation with its actual response. Do not assert a predetermined verdict. |
| Performance data | Check frozen run and dataset IDs, matrix orientation and totals, metric rounding and missing-data behaviour. Never reopen dataset files or rerun evaluations. |
| Later extension | Check restricted-page fallback, stale results after navigation, permissions, and parity for identical input and model version. |

## 15. Reference guidance

- Nielsen Norman Group, usability heuristics: https://www.nngroup.com/articles/ten-usability-heuristics/
- W3C, WCAG 2.2: https://www.w3.org/TR/WCAG22/
- GOV.UK Design System, textarea: https://design-system.service.gov.uk/components/textarea/
- Microsoft, Human-AI interaction guidance: https://www.microsoft.com/en-us/research/project/guidelines-for-human-ai-interaction/
- scikit-learn, probability calibration: https://scikit-learn.org/stable/modules/calibration.html
- Chrome Side Panel API: https://developer.chrome.com/docs/extensions/reference/api/sidePanel
- Chrome activeTab permission: https://developer.chrome.com/docs/extensions/develop/concepts/activeTab
- shadcn/ui Vite installation: https://ui.shadcn.com/docs/installation/vite

These are implementation reference links; this specification does not claim a fresh verification of their current contents.
