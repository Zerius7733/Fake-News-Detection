# Experiment index

| Run | Training / selection | Main assessment result | Holdout status | Details |
|---|---|---|---|---|
| `isot-tfidf-lr-v1` | Frozen ISOT article train split; 12 TF-IDF/logistic-regression configurations selected on validation | Selected LR accuracy 99.16%, macro F1 0.9915; majority accuracy 55.36%, macro F1 0.3563 | Calibration/test dataset files unopened; probabilities uncalibrated | [Comparison](metrics/isot-baselines-v1/comparison.md) |
| `isot-tfidf-lr-sigmoid-v1` | Frozen selected classifier; grouped five-fold sigmoid assessment within calibration, then final sigmoid fit to full calibration split | OOF Brier 0.007581 -> 0.006100; log loss 0.037990 -> 0.026288; confidence ECE 1.93% -> 0.36% | Only calibration opened; test unopened/unevaluated; high-confidence errors increased 5 -> 9 | [Calibration assessment](metrics/isot-calibration-v1/comparison.md) |
| `isot-test-v1` | Three checksum-pinned artifacts and existing decision rules; no fitting or selection | Test accuracy: majority 55.37%, raw LR 99.19%, sigmoid LR 99.16%; sigmoid Brier 0.006260 vs raw 0.007589 | Only test opened; artifacts unchanged; sigmoid has one more classification error and more >=90%-confidence errors | [Frozen final test](metrics/isot-test-v1/comparison.md) |

Rows describe distinct historical stages: baseline selection uses validation; calibration assessment uses OOF predictions within calibration; the final frozen test row independently measures the saved artifacts. None is factual-verification accuracy. Keep each future experiment's configuration, dataset/split version, code/runtime and artifact checksums with its results. Use a new run ID for changed experiments; do not select models against the now-observed final test set.

## Deferred: transformer comparison

Planned after the baseline web demo; no training or evaluation has started.
Assess a smaller candidate such as DistilBERT against the frozen baseline,
including classification quality, calibration, complete-article handling,
latency/memory and faithful explanations. Use training/validation for model
selection and a fresh untouched final evaluation set for both models, since
the existing ISOT test outcomes are already known. Keep claims separately
evaluated and experimental until validated. See the
[deferred experiment protocol](../PROJECT_PLAN.md#deferred-experiment-transformer-comparison).
