# Frozen final test comparison: ISOT article v1

All three pre-existing artifacts were evaluated on the same 3,827 test articles (2,119 real; 1,708 fake), in 3,787 duplicate groups. The models, input snapshot and metric protocol were checksum-pinned in [configuration](../../../research/configs/test_evaluation_v1.json) before this evaluation. No classifier/calibrator refit, threshold tuning, feature change, configuration search or model selection used test results.

## Classification and probability results

| Frozen model | Test accuracy | Macro F1 | Brier score | Log loss | Confidence ECE |
|---|---:|---:|---:|---:|---:|
| Majority class (always real) | 55.37% | 0.3564 | 0.446303 | 16.086376 | 44.63% |
| Uncalibrated TF-IDF + logistic regression | 99.19% | 0.9918 | 0.007589 | 0.036997 | 1.88% |
| Frozen sigmoid-calibrated TF-IDF + logistic regression | 99.16% | 0.9915 | 0.006260 | 0.023378 | 0.33% |

Brier score is mean squared error of P(fake); log loss uses probability clipping at the numerical epsilon for exact 0/1 outputs. Lower Brier/log loss/ECE is better. Confidence is the probability of the displayed predicted class. ECE uses the previously specified 10 equal-width bins, excluding empty bins. Fake-class ECE is 1.98% before sigmoid and 0.35% after; confidence ECE compares max-class probability to correctness instead of fake-class frequency.

The calibrated artifact improves aggregate probability quality on this held-out split, but the uncalibrated artifact has one fewer classification error (31 versus 32). This is a reported trade-off, not a reason to change a threshold or select a configuration against test. The majority baseline's probabilities are degenerate (100% real); its poor probability scores do not represent a useful confidence estimator.

### Class-level performance

| Model / class | Precision | Recall | F1 | Test support |
|---|---:|---:|---:|---:|
| Uncalibrated / real | 0.9897 | 0.9958 | 0.9927 | 2,119 |
| Uncalibrated / fake | 0.9947 | 0.9871 | 0.9909 | 1,708 |
| Calibrated / real | 0.9911 | 0.9939 | 0.9925 | 2,119 |
| Calibrated / fake | 0.9924 | 0.9889 | 0.9906 | 1,708 |

Confusion matrices use actual rows and predicted columns, both in `[real, fake]` order:

| Model | Actual real -> predicted real / fake | Actual fake -> predicted real / fake |
|---|---|---|
| Majority | 2,119 / 0 | 1,708 / 0 |
| Uncalibrated | 2,110 / 9 | 22 / 1,686 |
| Calibrated | 2,106 / 13 | 19 / 1,689 |

The saved sigmoid changes seven labels relative to the base: it corrects three errors and introduces four errors. The existing class prediction rules are preserved and checked against the class-order argmax, equivalent to the original 0.5 binary boundary with a tie assigned to real. No alternate boundary was tried.

## Confidence estimates

| Diagnostic | Uncalibrated | Frozen sigmoid |
|---|---:|---:|
| Mean confidence | 97.31% | 98.95% |
| Actual accuracy | 99.19% | 99.16% |
| Mean confidence minus accuracy | -1.88 percentage points | -0.22 percentage points |
| Articles assigned >=90% confidence | 3,586 | 3,723 |
| Errors assigned >=90% confidence | 2 | 7 |
| Mean confidence on errors | 68.19% | 73.35% |

Confidence becomes closer to observed accuracy in aggregate, while confident mistakes remain and become more numerous at the fixed 90% diagnostic threshold. The threshold is solely a reporting statistic; it does not trigger a learned recommendation or abstention. All results still require independent verification before being treated as factual evidence. Sparse mid-confidence bins make their empirical frequencies noisy; neither ECE nor this one held-out corpus guarantees confidence quality for every input or a new domain.

![Frozen test probability and confidence reliability](test_reliability.png)

Exact reliability-bin counts, predicted means and observed frequencies are in [test_metrics.json](test_metrics.json), including the majority baseline. ID-only labels/predictions/probabilities for all three models are in [test_predictions.csv](test_predictions.csv); article text remains in ignored data files.

## Integrity checks and scope

- Twenty-five offline tests passed. They cover frozen inference/no-refit guards, snapshot integrity, probability/metric calculations and state/cache handling in addition to the preparation/calibration tests.
- Runtime fitting methods (`fit`, `partial_fit`, `fit_transform`, `fit_predict`) were blocked on loaded models and nested pipeline/frozen/calibration estimators. Prediction succeeded without calling them.
- Artifact and prior-manifest SHA-256 values match the pre-evaluation pins. In-memory fingerprints include vocabulary, IDF, coefficients, intercepts, sigmoid parameters, actual stop words and configuration. They omit only `_stop_words_id`, a process-local identity cache refreshed by scikit-learn after loading; a regression test confirms that actual coefficient changes are still detected.
- Only the test article file was opened by the evaluator. Train/validation/calibration article opens were blocked. Test file contents are unchanged and match the frozen preparation checksum; previous duplicate-split verification is also checksum-pinned.
- Independent arithmetic from the saved prediction CSV reproduced all confusion matrices, accuracy, macro F1, Brier/log-loss, both ECE definitions, error counts and probability/prediction agreement. See [test_checks.json](test_checks.json).
- [Evaluation manifest](../../../artifacts/evaluations/isot-test-v1/manifest.json) records completed test status, exact inputs, script/config checksums and result checksums. Earlier model manifests retain their historical pre-test status to preserve their hashes; this separate evaluation record supplies the current assessment.

These are final held-out estimates for this particular ISOT lexical-group-aware split. They do not establish factual verification, short-claim accuracy, publisher-held-out or chronological generalisation, or exhaustive semantic-duplicate separation. No deployment recommendation or model switch was inferred from test results. Keep these test outcomes as reporting evidence; future substantive tuning requires development data and an appropriately fresh final evaluation protocol.

## Reproduce the same frozen comparison

Use the recorded baseline/calibration environment and already prepared checksum-matching files:

```powershell
python -m pip install -r research/requirements-calibration.txt
python -m unittest discover -s research/tests/unit -v
python research/evaluate.py
```

Reproduction replays the same models and decision rules and rewrites this run's named metrics/prediction/plot outputs. It does not train models. Use the saved metrics for routine reading rather than running new test-based searches. No hyperparameter, calibration method, class weight, feature setting or threshold was adjusted after seeing these test results.
