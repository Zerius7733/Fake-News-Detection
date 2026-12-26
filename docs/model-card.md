# Model card: ISOT TF-IDF + logistic regression v1

## Status and intended use

Version `isot-tfidf-lr-v1` is a research baseline for English-language article-body classification, trained on the frozen ISOT training split and selected using validation. Derived version `isot-tfidf-lr-sigmoid-v1` adds sigmoid calibration while keeping the base pipeline frozen. The [frozen final test comparison](../reports/metrics/isot-test-v1/comparison.md) is now complete; no tuning or model switch used test results. Short claims remain experimental. This model recognises patterns associated with dataset classes; it does not independently verify facts.

## Training and selection

Dataset: [isot-article-v1](dataset-card.md). Training: 26,791 articles. Validation: 3,828 articles. Labels: real = 0, fake = 1. Inputs are body text only; no metadata is concatenated as features. Article text is not truncated by this TF-IDF implementation. The [API](api.md) rejects inputs beyond configurable operational caps (100,000 Unicode code points and 1 MiB encoded body by default); these are not scientifically validated length thresholds.

Selected pipeline: word unigrams/bigrams, TF-IDF fitted on train only (`min_df=2`, 100,000-feature cap), logistic regression with `liblinear`, C=10 and balanced class weights. Seed 42; solver tolerance 0.0001, max 1,000 iterations; convergence achieved in 8 iterations. A 12-candidate validation search used macro F1 and then accuracy; the fitted selected model was not retrained on validation data. See [training configuration](../research/configs/baseline_v1.json) and [complete results](../reports/metrics/isot-baselines-v1/comparison.md).

The majority-class comparator predicts real for every input because real is the training majority.

## Validation results

| Model | Accuracy | Macro F1 |
|---|---:|---:|
| Majority class | 55.36% | 0.3563 |
| TF-IDF + logistic regression | 99.16% | 0.9915 |

Selected confusion matrix: actual real -> 2,110 real / 9 fake; actual fake -> 23 real / 1,686 fake. Validation has been used for selection; these are not unbiased final test scores. Known dataset source/style/topic shortcuts can inflate apparent generalisation even with lexical-duplicate grouping.

## Frozen final test results

All three saved artifacts were assessed on 3,827 held-out articles (2,119 real; 1,708 fake), after the model and sigmoid were frozen:

| Model | Accuracy | Macro F1 | Brier score | Log loss | Confidence ECE |
|---|---:|---:|---:|---:|---:|
| Majority class | 55.37% | 0.3564 | 0.446303 | 16.086376 | 44.63% |
| Uncalibrated LR | 99.19% | 0.9918 | 0.007589 | 0.036997 | 1.88% |
| Frozen sigmoid LR | 99.16% | 0.9915 | 0.006260 | 0.023378 | 0.33% |

Sigmoid improves aggregate probability estimates on this split while producing one more classification error (32 versus 31). It corrects three raw-model errors and introduces four, with no decision-rule changes after testing. Errors assigned >=90% confidence increase from 2 to 7. This records the trade-off; it is not a test-driven threshold/model-selection step. Full class/confidence diagnostics and untouched artifact checksums are linked from the [test report](../reports/metrics/isot-test-v1/comparison.md). Generalisation beyond this historical/source-biased article corpus is not established.

## Probabilities and explanations

`predict_proba` class order is `[real, fake]`. The original baseline probabilities remain **uncalibrated**, with validation Brier score 0.00743447. That historical baseline run opened neither calibration nor test data.

The derived sigmoid artifact is fitted on all 3,828 reserved calibration articles. Grouped five-fold OOF assessment within that split reduced Brier score from 0.00758128 to 0.00609977, log loss from 0.03799026 to 0.02628816, and predicted-class confidence ECE from 1.93% to 0.36%. These assess fold-fitted calibrators, not an independent test of the final full-fit artifact. Mean confidence increased from 97.36% to 98.96%; high-confidence (>=90%) errors also increased from 5 to 9 in OOF assessment. See the [calibration comparison](../reports/metrics/isot-calibration-v1/comparison.md) for reliability curves, fold coverage, in-sample/full-fit distinctions and limitations. Test article access was blocked throughout calibration; a separate frozen test assessment is now complete as reported above.

Calibration coverage is article-domain only. Neither fitted sigmoid nor aggregate ECE establishes factual truth or reliable confidence for short claims/new publishers. Keep factual-verification guidance visible for either class.

The [local explanation adapter](explanations.md) now multiplies each present TF-IDF value by its frozen coefficient, shows strongest supporting/opposing words and phrases, and checks full-score reconstruction plus the actual sigmoid mapping. It preserves final-model predictions and reports the intercept/omitted contributions separately. Verified original-text occurrences and nonoverlapping highlights are provided where token alignment permits; otherwise the ranked features remain available. These explain the raw linear decision score, not percentages of calibrated confidence, causal effects or factual evidence. The Python adapter/CLI and [FastAPI service](api.md) are implemented and real HTTP responses match direct inference; web presentation is not yet implemented.

## Artifacts and reproducibility

The bundled fitted pipeline is `artifacts/models/isot-tfidf-lr-v1/tfidf_logistic_regression.joblib`; the bundled comparator is `majority.joblib` in the same directory. Trackable [baseline manifest](../artifacts/models/isot-tfidf-lr-v1/manifest.json) records the historical uncalibrated run. The bundled calibrated artifact is `artifacts/models/isot-tfidf-lr-sigmoid-v1/calibrated_model.joblib`, with its own [calibrated manifest](../artifacts/models/isot-tfidf-lr-sigmoid-v1/manifest.json). The original artifacts remain unchanged. Load artifacts only from the project's own trusted training output, using matching dependency versions. Save/load prediction parity passed for the baseline models on validation and the calibrated model on all calibration articles.

Use the commands in the linked baseline, calibration and test comparison reports to reproduce. The separate [evaluation manifest](../artifacts/evaluations/isot-test-v1/manifest.json) records completed test status; baseline/calibration manifests remain immutable historical snapshots. The local API is implemented and verified; public deployment is not configured. The explanation/API layers add no retraining/tuning; remaining work includes the web client, explanation presentation and documented error/shortcut analysis on suitable development data. Do not use the now-observed test outcomes for further tuning.
