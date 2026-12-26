# Sigmoid calibration assessment — test unopened

The selected TF-IDF/logistic-regression pipeline was frozen. Sigmoid calibration was fitted using the reserved calibration split only: 3,828 articles (2,119 real; 1,709 fake), in 3,793 duplicate groups. No training, validation or test article files were opened in this stage. The original base model, vocabulary, IDF, coefficients, intercept and on-disk artifacts remain unchanged.

## Assessment protocol

The method (sigmoid) was specified before looking at calibration outcomes; no search over methods or thresholds was performed. Five stratified, group-preserving folds were used **within calibration** to assess the procedure. Each article's out-of-fold (OOF) probability comes from a sigmoid fitted without that article or its duplicate group. The underlying classifier is the same already trained, frozen base in every fold. Each fold has zero group overlap and every calibration record receives exactly one OOF prediction.

A separate final sigmoid was then fitted on all 3,828 calibration articles and saved as `isot-tfidf-lr-sigmoid-v1`. OOF results assess the fold-fitted calibration procedure; they are not independent measurements of that final full-fit artifact. Final-model testing remains deferred. The full-fit model's results on its own calibration examples are recorded only as explicitly in-sample diagnostics in [the metrics JSON](calibration_metrics.json).

## Before versus after on the same calibration articles

| Measure | Before (frozen base) | After (grouped OOF sigmoid) |
|---|---:|---:|
| Fake-class Brier score, lower better | 0.00758128 | **0.00609977** |
| Log loss, lower better | 0.03799026 | **0.02628816** |
| Fake-probability ECE, 10 uniform bins | 1.93% | **0.43%** |
| Predicted-class confidence ECE, 10 uniform bins | 1.93% | **0.36%** |
| Mean predicted-class confidence | 97.36% | 98.96% |
| Classification accuracy | 99.29% | 99.32% |
| Mean confidence minus accuracy | -1.93 percentage points | -0.36 percentage points |
| Classification errors | 27 | 26 |
| Articles assigned >= 90% confidence | 3,584 | 3,722 |
| Errors assigned >= 90% confidence | 5 | **9** |
| Mean confidence on incorrect predictions | 71.86% | **78.22%** |

Aggregate probability metrics improved: the uncalibrated model was underconfident on average on these articles, and the sigmoid generally increases confidence. However, incorrect predictions can become more confident as well; the count of >=90%-confidence errors increased despite one fewer total OOF error. Calibration does not make individual predictions trustworthy or eliminate confident mistakes.

Confidence is the maximum predicted class probability; ECE compares it to correctness within bins. Fake-probability ECE instead compares P(fake) to the observed fake fraction. Bins are left-inclusive/right-exclusive, with probability 1.0 included in the final bin; empty bins do not contribute. ECE depends on binning and sample size. Some mid-confidence bins have very few examples, so their plotted empirical frequencies are noisy; no statistical-significance or domain-transfer guarantee is claimed.

![Before/after article probability and confidence diagnostics](reliability.png)

The reliability diagrams and histogram use OOF after-calibration probabilities, not the optimistically fitted full-calibration probabilities. Exact bin counts/averages are available in `calibration_metrics.json`, with ID-only per-record results in [calibration_predictions.csv](calibration_predictions.csv).

Tabular confidence-bin values (displayed ranges follow the interval convention above):

| Confidence range | Before n | Before mean confidence | Before accuracy | OOF after n | OOF mean confidence | OOF accuracy |
|---|---:|---:|---:|---:|---:|---:|
| 0.5-0.6 | 26 | 54.88% | 69.23% | 19 | 55.73% | 73.68% |
| 0.6-0.7 | 34 | 65.13% | 85.29% | 16 | 64.88% | 75.00% |
| 0.7-0.8 | 51 | 75.56% | 90.20% | 27 | 75.45% | 88.89% |
| 0.8-0.9 | 133 | 85.73% | 96.99% | 44 | 86.73% | 88.64% |
| 0.9-1.0 | 3,584 | 98.72% | 99.86% | 3,722 | 99.64% | 99.76% |

The raw calibration confusion matrix is `[[2109,10],[17,1692]]`; OOF calibrated is `[[2108,11],[15,1694]]`, using actual rows / predicted columns in real,fake order. There are three changed OOF labels. The saved full-fit sigmoid changes four labels relative to the base on these same examples; its in-sample accuracy remains 99.29% (27 errors). This distinction is why OOF numbers must not be presented as a direct independent test score of the saved model. None of these values should be compared as though they use the earlier baseline validation examples: this report uses the separate calibration split.

## Saved model and usage

Ignored artifact: `artifacts/models/isot-tfidf-lr-sigmoid-v1/calibrated_model.joblib`. It contains the frozen TF-IDF/classifier and fitted sigmoid wrapper. The original uncalibrated artifact is preserved for reproducibility and future local linear feature contributions.

The [calibrated manifest](../../../artifacts/models/isot-tfidf-lr-sigmoid-v1/manifest.json) records source/config/dataset/model checksums, class order `[real, fake]`, method, runtime versions and assessment scope. The map is assessed for the ISOT article setting; short claims and unfamiliar sources remain unvalidated uses. A UI may label article outputs as estimated calibrated model probabilities with limitations; it must not describe them as the probability that an article is factually true/false or label claim confidence as validated by this article calibration.

The verification recommendation remains "Further verification required" for either class. Linear text contributions explain the original pre-calibration decision score, not percentages of the calibrated confidence. A user-facing explanation service and final test evaluation are still pending.

## Verification and reproduction

- Twenty offline unit tests passed, including hand-computed probability metrics, probability/bin boundaries, zero base refits, group-preserving/reproducible OOF assignment and blocked test/train/validation access.
- An independent calculation from the saved prediction CSV reproduced Brier/log-loss, both ECE definitions, mean confidence, errors and high-confidence errors. All 3,828 IDs are unique, and all members of each of the 3,793 groups share one OOF fold. See [calibration_checks.json](calibration_checks.json).
- Saved/reloaded calibrated predictions agree for all calibration examples (probability absolute tolerance 1e-12).
- Original model and dataset metadata hashes are unchanged. Calibration-file contents are unchanged. Learned base-model state is unchanged in memory as well as on disk.
- A runtime audit hook forbids train/validation/test article opens. The observed dataset access set is exactly `calibration`; no test performance was calculated.

Use the recorded Python 3.14.2 environment and dependency versions in [requirements-calibration.txt](../../../research/requirements-calibration.txt):

```powershell
python -m pip install -r research/requirements-calibration.txt
python -m unittest discover -s research/tests/unit -v
python research/calibrate.py
```

The command checks [the pinned configuration](../../../research/configs/calibration_v1.json) and source snapshots, then deterministically regenerates the named calibration artifact, prediction CSV, metrics and aggregate plot. It does not refit the classifier, select another configuration or evaluate the test set. Keep the final full-fit sigmoid frozen for a later explicitly authorised test evaluation; do not repeatedly tune against test outcomes.
