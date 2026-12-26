# Local textual feature explanations

[research/explain.py](../research/explain.py) exposes `FrozenTextExplainer` for the existing frozen calibrated model. It does not fit, tune, truncate text, change thresholds or write model files. Its configuration pins the base/calibrated artifacts, historical manifests and completed test-evaluation provenance. The Python adapter/CLI is now wrapped by [the FastAPI service](api.md); web presentation is not implemented yet.

## What the values mean

For a submitted text, the frozen vectoriser computes a sparse TF-IDF vector `x`. The binary logistic regression has coefficient `w[j]` for each learned word/phrase feature and intercept `b`:

```text
feature_contribution[j] = x[j] * w[j]
raw_fake_log_odds = intercept + sum(all active feature contributions)
P_calibrated(fake) = sigmoid(-(a * raw_fake_log_odds + b_sigmoid))
```

Coefficients are oriented toward numeric class 1 (`fake`). Positive contributions raise the raw fake-class score; negative contributions raise the raw real-class score. Zero-weight contributions are omitted from ranking. The intercept is shown separately in technical details rather than invented as a word feature. The fitted sigmoid is increasing for the supported artifact, so contribution directions remain valid, although its offset can change the final class at the unchanged 0.5 probability boundary.

Contributions explain the pre-calibration linear decision score, in log-odds units. They are **not percentages of confidence, factual evidence, generic suspicious-word scores or causal effects**. Repeated words and correlated unigram/bigram features can both affect the vector. Deleting a word also changes n-grams and TF-IDF normalisation, so a displayed value is not a counterfactual deletion effect.

The final prediction and score come from the actual frozen calibrated wrapper. By default, show up to five nonzero features toward that prediction and five opposing it, ranked by absolute contribution with deterministic name tie-breaking. Retain raw signed values and `supports_class`, even when calibration changes the final class relative to the raw score. `top_k` changes presentation only; it cannot change prediction/probability. No words are excluded from explanations merely because their influence looks like a source/style shortcut.

## Fidelity and integrity

Every response checks that the intercept plus **all** active contributions reconstructs the classifier decision score within 1e-10 absolute/relative tolerance. Technical details separately report displayed and omitted contribution sums; the selected top features alone need not sum to the score. The actual saved sigmoid's score mapping must match the frozen wrapper's fake-class probability within 1e-12 tolerance.

The base pipeline supplied for attribution must have identical learned/configuration state to the pipeline embedded in the calibrated artifact. Vocabulary, IDF, coefficients, intercept, class ordering and sigmoid parameters are checked before and after inference. These signatures use explicit learned/configuration data rather than scikit-learn's process-local identity caches. Changed state is an error, not a reason to refit automatically. Artifact checksums are checked when loading the adapter. Unsupported class order, nonfinite parameters, non-word/nonlinear or non-increasing calibration configurations fail explicitly.

## Result contract

The adapter returns the planned four-part result and model metadata:

- `prediction`: actual model class `real` or `fake`; `display_label` maps these to "Likely reliable" / "Potentially misleading".
- `score`: the probability of that predicted class, its type and class identifier. Article outputs use `calibrated_probability`, with the existing ISOT-domain limitation. Claims are `experimental` and their article-fitted mapped probability is labelled `uncalibrated_probability` because calibration has not been validated for claims; a warning states that the same frozen article sigmoid was applied.
- `explanation.method`: `linear_local_contribution`; `units`: `pre_calibration_log_odds`; `reference_class`: `fake`.
- `explanation.features`: ranked `feature`, signed `contribution`, `supports_class`, `relation_to_prediction`, actual `tfidf_value`/`coefficient`, verified occurrences/counts when available.
- `explanation.details`: intercept, active/nonzero feature counts, complete/displayed/omitted sums, raw/reconstructed score, reconstruction error, raw class/calibration-change flag and sigmoid mapping checks. These are technical details, not additional user-facing factual claims.
- `recommendation`: always "Further verification required", for either class.
- `warnings`: factual-verification limitation, explanation scope, input-type/domain coverage and applicable missing-feature/mapping/calibration-change conditions.

No matched vocabulary produces `status: no_matching_features` and an empty feature list. A separate `no_nonzero_contributions` status covers matching features whose coefficients are all zero. The model's actual intercept/sigmoid prediction is preserved, but the response explicitly says that no textual contributions support explaining it. This does not invent an abstention rule or an uncertainty detector. Empty/whitespace-only text, invalid input type and invalid display count are rejected.

## Original-text spans and repeated phrases

For supported default word tokenisation, original tokens are aligned against the fitted preprocessor/tokenizer and their unigram/bigram multiplicities are verified against the actual analyzer. Offsets are zero-based **Unicode code points**, end-exclusive, referring to the exact submitted string. The returned `text` must equal `submitted_text[start:end]`. Phrase spans can include punctuation/newlines between adjacent retained tokens. The original text is never rewritten.

Unicode lowercasing can change token boundaries (for example, an uppercase dotted-I word). If original and fitted tokenisation do not align, or preprocessing is unsupported, the engine returns the real ranked features but no offsets/highlights, with an explicit unavailable status. It never guesses substring positions.

Every selected feature retains all verified occurrences. `highlights` is a separate nonoverlapping display selection: strongest absolute document-level contribution first, then longer span, start and name. The full ranked features and occurrence lists remain available even when a highlight loses an overlap. Adjacent spans are allowed.

**A repeated feature's contribution belongs to the document feature as a whole.** Every highlight references that same value with `contribution_scope: document_feature_total_not_per_occurrence`. Never sum repeated highlight references, treat them as marginal occurrence effects or build the contribution chart from highlight rows. Build bars from `features`, once per feature. Use `supports_class`/`relation_to_prediction` to label direction instead of interpreting negative as intrinsically "bad".

JavaScript string indices are UTF-16 units. Convert code-point offsets before using `String.slice`, or use `Array.from(text).slice(start, end).join("")` for a code-point slice. Render article/occurrence strings as escaped text, never raw HTML. The engine returns data only; no HTML or JavaScript is executed.

## Use

With the recorded baseline dependencies installed, from the repository root:

```powershell
python research/explain.py --text "The committee published its report after reviewing the available evidence. Officials said further research is needed."
python research/explain.py --text "A short claim supplied by the user." --input-type claim
python research/explain.py --text-file my_article.txt --top-k 5
```

The CLI prints JSON and does not save submitted text/results automatically. Its runtime guard blocks raw/processed dataset file reads; supply fresh user text rather than reopening the test split for tuning. `top_k` is 1-50 per direction (default 5), a display count rather than a scientific threshold. The library adapter can be reused by a future API:

```python
from research.explain import FrozenTextExplainer

explainer = FrozenTextExplainer()  # Load once at service startup.
result = explainer.analyze(article_text, input_type="article", top_k=5)
```

`from_models` exists for controlled synthetic fixtures and does not fit estimators; production code should use the checksum-pinned loader. The [backend](../backend/README.md) now implements startup-only loading, one outstanding analysis, bounded requests/text, structured transport errors and timeouts. The engine itself still takes supplied text only. State hashing is performed for each call and deployment capacity/latency has not been benchmarked.

The [synthetic examples and verification](../reports/explanations/linear-local-v1/verification.json) exercise the actual production artifacts without opening corpus files. Demo inputs are authored strings with no ground-truth label; their predictions must not be presented as validated real-news examples. Tests include hand-controlled linear arithmetic, omitted contributions, class-direction changes from sigmoid, repeated/overlapping phrases, emoji offsets, Unicode fallback, zero-feature/zero-weight cases, no refits and model-state corruption detection.

Run `python research/verify_explanations.py` to regenerate these production-artifact fidelity checks on the fixed synthetic examples, and `python -m unittest discover -s research/tests/unit -v` for the offline suite. The [verification summary](../reports/explanations/linear-local-v1/README.md) includes an actual example and the current check results.
