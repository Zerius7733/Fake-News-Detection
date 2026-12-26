# Shared inference API v1

Routes: [backend/app/routes.py](../backend/app/routes.py); application assembly: [backend/app/main.py](../backend/app/main.py). [OpenAPI export](openapi.json) is the machine-readable contract generated from the implemented Pydantic schemas. The service loads the frozen calibrated model once during application startup and retains its decision rule and explanation semantics. This is a local research prototype, not an independent fact-checking service.

## Endpoints

| Method | Path | Behaviour |
|---|---|---|
| GET | `/health` | 200 readiness and model version only when inference resources loaded successfully; otherwise structured 503 |
| GET | `/v1/models` | Selected model ID/version/default alias, class/display mapping, accepted/evaluated input types, calibration/domain coverage and effective input limits |
| POST | `/v1/analyze` | Classify supplied text and return the typed score, explanation, recommendation and limitations |

The single served model is `isot-tfidf-lr-sigmoid-v1`; `default` is an alias for that same artifact. Trained majority/uncalibrated comparators remain offline evaluation baselines, not alternative HTTP prediction models. Requests to other IDs fail with `unknown_model`. Paths are exact; no `/api` prefix or URL-extraction endpoint is implemented.

## Analysis request

Content-Type must be `application/json`:

```json
{
  "text": "The committee published a report.",
  "input_type": "article",
  "model": "default",
  "include_explanation": true
}
```

`text` and `input_type` are required. Text must be a nonempty/ non-whitespace Unicode string, with no unpaired surrogate code points. Its original whitespace and code-point positions are preserved. `input_type` is `article` or `claim`, never guessed from length. `model` defaults to `default`; `include_explanation` defaults to the strict JSON boolean `true`. Unknown fields, numeric text and string booleans are rejected.

Default caps: 100,000 Unicode code points and 1,048,576 bytes for the entire encoded HTTP body. Byte limits include JSON syntax/escaping, so character and encoded-size caps are independent. Over-limit inputs are rejected, never silently shortened. Effective character caps are exported as OpenAPI `maxLength` and in the model catalogue; runtime character-limit failure uses 413.

## Result

The response preserves the [implemented explanation adapter](explanations.md):

- `prediction`: `real` / `fake`; `display_label`: "Likely reliable" / "Potentially misleading".
- `score`: finite value in [0,1], `type`, and `class` equal to `prediction`.
- `model_version`, `input_type`, `evaluation_status`, `explanation_version`.
- `explanation`: method, signed feature contributions, verified occurrences/highlights and fidelity/calibration details; null when explicitly omitted.
- `recommendation`: "Further verification required" for either class.
- `warnings`: factual-verification, input/domain, feature/mapping and calibration limitations as applicable.

Articles use `calibrated_probability` with evaluated coverage limited to the historical ISOT article setting. Claims use `uncalibrated_probability` and `experimental` coverage: the unchanged article-fitted sigmoid is applied, but claim performance/calibration is unvalidated. `evaluated` describes coverage, not correctness of the particular submission.

`include_explanation: false` returns `explanation: null` while preserving every other result field. The adapter's integrity checks still run; this flag is response presentation, not a faster alternate model. By default explanations show up to five supporting and five opposing features.

Contributions are raw fake-class log-odds terms (`TF-IDF * coefficient`), not shares of confidence or factual evidence. Source/style-associated words may legitimately appear. Intercept and omitted terms are separate. Offsets are zero-based Unicode code points, exclusive end, against the exact submitted text; JavaScript must convert UTF-16 indices appropriately. Unicode alignment failures return a feature list without guessed highlights. Repeated highlight values reference a document feature total and must not be summed; contribution bars should consume `features` once per feature. The service validates returned class/score context, finite probabilities and original-text spans before sending a success response.

No account, database, remote fact-checking API, URL fetching, automatic training or feedback storage is used. The [web client](../frontend/README.md) sends text to this backend for inference. Application code writes no article history and does not log submitted text.

## Error contract

Application/request errors have this envelope; missing field association is null:

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Provide nonempty valid Unicode text.",
    "field": "text"
  }
}
```

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `invalid_request` | Invalid request framing/header or other HTTP parsing failure |
| 404 | `not_found` | No such route |
| 405 | `method_not_allowed` | Unsupported HTTP method |
| 413 | `request_too_large` | Encoded request body exceeds byte cap |
| 413 | `text_too_long` | Text exceeds character cap; field = text |
| 415 | `unsupported_media_type` | Analysis request is not application/json |
| 422 | `invalid_json` | Malformed JSON |
| 422 | `invalid_input` | Missing/invalid field, invalid Unicode or unexpected field |
| 422 | `unknown_model` | Unsupported model ID; field = model |
| 429 | `rate_limited` | Analysis attempt quota exhausted; Retry-After supplied |
| 503 | `model_unavailable` | Missing/incompatible startup resources or invalid/failed inference; no successful prediction returned |
| 503 | `service_busy` | Another analysis is still running; Retry-After supplied |
| 504 | `inference_timeout` | Response timeout; underlying inference retains the slot until completion |
| 500 | `internal_error` | Unexpected application failure; generic message only |

Validation responses omit Pydantic's input/context payload so errors cannot echo the article. Operational logs record only exception types. A failed integrity/inference check marks readiness unavailable until restart; the server never guesses a result, automatically retrains, or reloads repeatedly per request. CORS preflight rejections are handled by standard CORS middleware rather than the application error envelope.

## Operational scope and frontend use

See [backend/README.md](../backend/README.md) for launch/environment commands. Default frontend origins are `http://localhost:5173` and `http://127.0.0.1:5173`. Exact origins only; no wildcard credentials. Analysis attempts, including invalid submissions, count toward the process-local 60/minute per-ASGI-client quota. The documented direct-local launcher disables trusted proxy headers so untrusted forwarding headers cannot reset the quota. Configure actual trusted proxy behaviour separately if deployment architecture changes.

One analysis executes at a time; the event loop remains available for health/catalogue/other failures. Do not queue unlimited retries. A 30-second response timeout cannot kill Python's already-running inference thread; the slot remains busy until it finishes. Client cancellation also does not start a parallel analysis. These are local prototype limits, not a measured public-service capacity guarantee. The application uses no request-body retention or analytics; the documented launch command disables access logs.

The real HTTP parity check compared complete article and claim responses with direct frozen-model inference, checked optional explanation omission, original emoji/code-point handling, CORS, limits and actual rate enforcement. See [verification](../reports/backend/api_smoke.json). Model artifacts and previous evaluation records are unchanged, and no dataset files were reopened. Frontend work can now use this OpenAPI contract and request lifecycle without inventing response fields or predictions.
