# NewsLens — Frontend Design Specification

**Project:** NTU FYP — Fake News Detection using NLP  
**Status:** Revision 2 — implementation-ready layout and architecture baseline  
**Audience:** Codex and project developers

## 1. Purpose and scope

Build a responsive web application and Chrome extension that expose a shared NLP classifier, starting with TF-IDF and n-grams and allowing later transformer comparison. Accept short claims and complete articles through the same text-input flow and shared API, with articles as the primary research target. Evaluate and disclose performance separately for each input type; accepting text does not establish validated performance on it. The interface must help users understand the predicted class, model score, and contributing features without implying that linguistic classification independently verifies facts.

NewsLens is a working product name. The layouts and design tokens below are the approved direction; exact routes, API schemas and implementation details are proposals to reconcile with the existing repository. Do not assume a backend feature exists until verified.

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
| Primary | `#1E3A8A` | Primary actions, active navigation |
| Background | `#F8FAFC` | Page canvas |
| Surface | `#FFFFFF` | Cards and panels |
| Text | `#0F172A` | Primary text |
| Secondary text | `#475569` | Supporting copy |
| Border | `#E2E8F0` | Decorative separators |
| Control border | `#64748B` | Inputs where boundary contrast is needed |
| Warning accent | `#D97706` | Bars and highlights |
| Warning text | `#92400E` | Readable warning text |
| Positive | `#15803D` | Reliable-news-like contributions |
| Focus | `#2563EB` | Visible keyboard focus |

- Font: Inter, with system sans-serif fallback. Article body: 16px, line height 1.65–1.8.
- Headings: 28–36px desktop, 24–28px mobile. Supporting text: 14–16px.
- Spacing: 4, 8, 12, 16, 24, 32, 48, 64px. Card radius: 12px; inputs/buttons: 8px.
- Maximum content width: 1280px; homepage form: approximately 760px.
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
| `/history` | Local history with explicit opt-in | Optional |

Header: brand/logo on left; Analyse, Methodology, Performance and Extension links on right. Use one RootLayout for all website routes: header, main content, footer. The header uses a centred max-width 1280px container, 24px desktop / 16px mobile gutters, and aligned navigation. The Extension link belongs with the other secondary navigation links, not as a floating button or standalone card on the analysis page. Collapse navigation into an accessible mobile menu; mark the current route with aria-current. The website /extension route is an informational page only, not an embedded browser side panel. Footer: project information, limitations and privacy notice. Do not invent contact details or affiliations.

## 5. Homepage

```text
+------------------------------------------------------------------+
| NewsLens                 Analyse  Methodology  Performance       |
+------------------------------------------------------------------+
|                                                                  |
|                  Read critically. Stay informed.                 |
|      Understand news through explainable natural language         |
|                            processing.                           |
|                                                                  |
|       +--------------------------------------------------+       |
|       | Paste text             Article URL               |       |
|       | Claim or article text                            |       |
|       | Input type: Claim / Article (default)             |       |
|       | +----------------------------------------------+ |       |
|       | | Paste a short claim or complete article...    | |       |
|       | |                                              | |       |
|       | +----------------------------------------------+ |       |
|       | 0 characters                       Try an example|       |
|       |                 Analyse text                     |       |
|       +--------------------------------------------------+       |
|           NLP-powered       Explainable results                  |
|             Classification is not factual verification.          |
+------------------------------------------------------------------+
```

Keep one primary action. Place the hero and form in the same centred content column. The form owns its validation and request feedback; do not render an idle status card, global API health badge, extension promotion, or floating notification beside the form. Any extension promotion belongs on /extension or a restrained footer link. Use a visible input label, multiline textarea, character count, example control, and prominent full-width Analyse text button. Label the textarea "Claim or article text" and provide an accessible Claim / Article choice (Article selected initially); preserve the draft when changing input type. Send the explicit `input_type` and do not guess it from text length. Examples must be clearly marked and editable. Preserve text during validation, failure and retry. Trim whitespace for validation; derive minimum/maximum length from model/backend requirements rather than inventing a scientifically meaningful threshold. If URL extraction is not implemented, hide that tab or clearly mark it unavailable. Keep separate text and URL drafts when switching tabs; article URL extraction sets article mode.

The page must explain that submitted content is sent to the backend before analysis. Do not claim privacy, local processing or non-retention unless verified.

## 6. Results page — primary FYP demonstration

Desktop: two-column workspace, approximately 55% article / 45% analysis, with generous gutters. Mobile: classification summary first, then article and detailed feature explanations in a single column. Keep a New analysis action; allow editing and resubmission without losing content.

```text
+------------------------------------------------------------------+
| NewsLens / Analysis                              New analysis    |
+-----------------------------------+------------------------------+
| SUBMITTED TEXT                    | MODEL CLASSIFICATION         |
| Article title (if supplied)       | Potentially misleading       |
|                                   | Model score: 0.82 [example]  |
| Original text with highlighted    | [====================-----]  |
| contributing words and phrases.   | Score interpretation         |
|                                   |------------------------------|
| Select a feature to locate it.    | Why this prediction?         |
|                                   | phrase A     + contribution  |
|                                   | phrase B     - contribution  |
|                                   | Model details [expand]       |
| Highlight legend                  | Limitations                  |
+-----------------------------------+------------------------------+
```

### 6.1 Prediction summary

Map actual trained classes to accessible display labels. Suggested labels: “Potentially misleading” and “Resembles reliable news”; show raw dataset class in technical details where useful. Never use “verified true”, “proven fake” or equivalent. A score is not a measure of factual accuracy.

- Display a calibrated probability as an estimated model class probability only if calibration has been performed and documented.
- Otherwise identify the actual score type (e.g. decision score or uncalibrated class probability). Do not turn arbitrary decision scores into percentages or progress bars.
- If score is missing, omit it rather than fabricate a value. If the backend supports abstention, present “Inconclusive” with guidance; do not invent an uncertainty threshold or imply the model supports abstention when it does not.

Show returned `input_type` and `evaluation_status` in result details. An experimental status requires a visible contextual limitation; it is evaluation coverage, not an uncertainty score. Use neutral "Submitted text" wording for the shared result view. Do not treat a model's article evaluation as evidence of short-claim performance, or vice versa.

### 6.2 Explainability

Show actual local contributions, not just generic suspicious-word lists. For a compatible binary linear classifier, local contributions may be computed as TF-IDF feature values multiplied by class-oriented coefficients; verify class ordering and model formulation. Other model types require a suitable explanation method. Global feature importance is not an individual prediction explanation.

Display ranked positive and negative contributions with a clear legend identifying which class each supports. Use a signed horizontal bar chart centred at zero when comparable signed values exist. Label numeric units and method. Feature selection should locate matching text where possible; preserve the original article. Use validated character offsets or a tested mapping from preprocessing to original text. If mapping is unreliable, show feature chips without inline highlights. Handle overlapping n-grams deterministically, and never inject article text as raw HTML.

Expand technical details to show available model version, preprocessing, explanation method, n-gram configuration and score type. Provide a visible limitation: text patterns alone do not establish whether claims are factually true.

## 7. Methodology and model performance

Methodology: explain the actual dataset, labelling approach, preprocessing, TF-IDF, n-grams, classifier, validation methodology, explainability method and limitations. Use the actual project configuration; do not assume a specific model or dataset.

Separate article and short-claim evaluation, with dataset-specific labels and sample counts. Mark unevaluated input types "Not evaluated / experimental" and avoid a combined headline metric across incompatible tasks. Articles remain the primary research target even if claim data is used for the initial development baseline.

Performance: display only measured results, with dataset/split, sample size, model version, class labels and evaluation date when available. Suitable metrics include accuracy, precision, recall, F1, confusion matrix, and ROC-AUC where applicable. Label averaging method and positive class. If cross-validation is used, report mean and variability and distinguish it from held-out test performance. Fit vectorisation inside the training pipeline to avoid leakage. Include accessible tabular alternatives to charts. Missing metrics should say “Not evaluated” or be omitted, never be fabricated.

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

The website /extension page uses RootLayout, a concise introduction, installation instructions and optionally an illustrative side-panel preview. Do not show an active install link unless a valid distribution target exists; for development, label unpacked-extension instructions accurately.

## 9. Technology and repository structure

Preferred stack: React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide React. Recharts is optional for meaningful evaluation charts. FastAPI is the preferred shared inference backend if consistent with the existing project. Choose compatible dependency versions based on the repository lockfile and supported runtimes. Do not migrate an existing working stack without a reason.

```text
frontend/
├── package.json                 # workspace scripts and package manager declaration
├── pnpm-workspace.yaml          # if pnpm is selected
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
│   │       │   └── ExtensionPage.tsx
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

Prefer the existing package manager and lockfile. If starting a new monorepo, pnpm workspaces are a proposed default. Each package declares its dependencies, exports and TypeScript configuration as needed. Configure shared package resolution and Tailwind source discovery for the installed Tailwind version so shared components are styled in both builds. Keep global CSS imports explicit and avoid duplicate resets. Root scripts should support web development, web build, extension build, type checking, linting and tests; document exact commands in the README.

The web build produces an independently deployable site. The extension build produces a separate unpacked Manifest V3 directory with manifest.json at its root, sidepanel.html, service worker and any required content scripts. Explicitly configure build entry points and ensure manifest paths match emitted files; a default single-page Vite build is insufficient. Bundle extension code locally, obey extension CSP and avoid remote executable code. Verify by loading the built directory in Chrome and testing extraction, messaging and the panel. Never deploy extension artifacts into website routes as a substitute for an extension build.

This is the preferred target architecture, not a mandate to migrate a working repository blindly. Inspect current code first, retain compatible structure and document mappings/deviations. Do not create empty packages or rewrite functional code solely for visual conformity. Do not add a backend or model dependency for presentation-only changes.

## 10. API integration (proposed contract)

Use the canonical planning contract in [PROJECT_PLAN.md, section 8](PROJECT_PLAN.md#8-shared-api-contract-implementation-target). The endpoint below is an implementation target, not an existing verified service. During implementation, keep the shared client and runtime validation aligned with the backend's generated OpenAPI schema. Do not maintain a separate response format for this frontend.

```http
POST /v1/analyze
Content-Type: application/json
```

```json
{"text":"Example article text supplied by the user.","input_type":"article","model":"default","include_explanation":true}
```

Illustrative response shape (not real output):

```json
{
  "prediction": "potentially_misleading",
  "score": {"value": 0.78, "type": "uncalibrated_probability", "class": "potentially_misleading"},
  "model_version": "example-only",
  "input_type": "article",
  "evaluation_status": "experimental",
  "explanation": null,
  "warnings": ["This prediction is not factual verification.", "Article performance has not been evaluated for this example model."]
}
```

`score` and `explanation` are nullable. Follow the canonical score types, feature/highlight structure, Unicode code-point offsets and structured error envelope; convert offsets correctly for JavaScript strings. Read `/v1/models` for accepted versus evaluated input types and model limits. Validate responses at runtime and handle unknown class labels safely. Configure the API base URL via environment variables; never include secrets in Vite client variables. Use HTTPS in deployment and configure backend CORS for the required origins. Handle network errors, timeouts, malformed responses, rate limits and server errors. Cancel or ignore outdated requests, including when input type changes; prevent duplicate submissions. Do not log full submitted text or send it to third parties without a documented requirement and disclosure.

## 11. UI states and accessibility

| State | Placement and behaviour |
|---|---|
| Empty / idle | Form placeholder and example action; no visible status banner or result card |
| Invalid | Directly below affected input, before the submit action; preserve draft |
| Loading | Spinner and “Analysing text…” inside submit button; prevent duplicate requests; announce status politely |
| Success | Render actual result and move focus to its heading on navigation; no redundant permanent success banner |
| Partial result | Inline within affected score or explanation section; show available data |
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

Render article content as escaped text, not HTML. Never expose credentials or model service secrets. Avoid persistent storage of raw articles by default; if the existing backend stores them, accurately disclose retention and assess whether storage is necessary. Avoid third-party tracking. If URL fetching is implemented, the backend must validate protocols, redirects, private-network destinations and payload limits to mitigate SSRF and related risks. Do not claim these protections are implemented before testing.

## 13. Implementation milestones

1. Audit repository and API; establish design tokens, shared types and application shell.
2. Implement homepage and complete request lifecycle with actual backend integration.
3. Implement results workspace and verified model explanations; test responsive and accessible states.
4. Add methodology and performance pages using actual project results.
5. Implement extension extraction, side panel and shared API client; test permissions and navigation.
6. Optional: URL extraction, secure report handoff, dark mode and opt-in history.

## 14. Acceptance criteria

- [ ] Homepage matches the clean centred input-first layout and supports editable example text.
- [ ] Valid claims and articles can be submitted through the same form and real inference API; input type, evaluation status and experimental limitations are displayed accurately.
- [ ] Empty, invalid, loading, failure, retry, partial and stale states are handled without losing input.
- [ ] Desktop result view places original article beside analysis; mobile uses readable single-column layout.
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

Suggested tests: score formatting, class mapping, signed contributions, overlapping highlights, malformed API response, failed request and retry, outdated request cancellation, mobile layout, extension restricted-page fallback and end-to-end article submission. Use the existing test framework, or consider Vitest and Playwright if none exists.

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
