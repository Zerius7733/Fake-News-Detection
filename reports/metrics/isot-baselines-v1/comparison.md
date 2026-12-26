# ISOT baseline comparison — validation only

Both models were fitted using the 26,791 training articles from `isot-article-v1`. Metrics below use only the 3,828 validation articles (2,119 real; 1,709 fake). No calibration or test article files were opened during this training run. An audit hook blocked file access to those two holdouts; observed dataset opens were train and validation only. No calibration, threshold tuning, train-plus-validation refit or final test evaluation was performed.

## Validation comparison

| Model | Accuracy | Macro F1 | Real-class F1 | Fake-class F1 |
|---|---:|---:|---:|---:|
| Majority class (always real) | 55.36% | 0.3563 | 0.7126 | 0.0000 |
| Selected TF-IDF + logistic regression | **99.16%** | **0.9915** | **0.9925** | **0.9906** |

The majority class was determined from training labels (14,831 real versus 11,960 fake), not from validation labels. Its hard predictions make it a sanity baseline rather than a useful probability estimator.

Selected logistic-regression validation details:

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Real (0) | 0.9892 | 0.9958 | 0.9925 | 2,119 |
| Fake (1) | 0.9947 | 0.9865 | 0.9906 | 1,709 |

Confusion matrix, rows = actual and columns = predicted:

| Actual / predicted | Real | Fake |
|---|---:|---:|
| Real | 2,110 | 9 |
| Fake | 23 | 1,686 |

There are 32 validation errors. The selected model's uncalibrated fake-class Brier score is 0.00743447 and log loss is 0.03847532. These are probability-quality measurements on the model-selection split, not evidence of certified/calibrated confidence or factual truth. Probability calibration remains a separate stage.

## Configuration selection

The planned 12-candidate grid was evaluated on validation, selecting macro F1 first, accuracy second, and the earlier/simpler configuration on exact metric ties. All 12 converged. No search expansion based on test data occurred.

| Word features | C | Class weighting | Validation accuracy | Macro F1 |
|---|---:|---|---:|---:|
| Unigrams | 0.1 | None | 96.37% | 0.9631 |
| Unigrams | 0.1 | Balanced | 96.60% | 0.9656 |
| Unigrams | 1 | None | 98.38% | 0.9836 |
| Unigrams | 1 | Balanced | 98.43% | 0.9841 |
| Unigrams | 10 | None | 99.01% | 0.9899 |
| Unigrams | 10 | Balanced | 99.03% | 0.9902 |
| Unigrams + bigrams | 0.1 | None | 96.50% | 0.9644 |
| Unigrams + bigrams | 0.1 | Balanced | 97.05% | 0.9701 |
| Unigrams + bigrams | 1 | None | 98.43% | 0.9841 |
| Unigrams + bigrams | 1 | Balanced | 98.54% | 0.9852 |
| Unigrams + bigrams | 10 | None | 99.11% | 0.9910 |
| **Unigrams + bigrams** | **10** | **Balanced** | **99.16%** | **0.9915** |

The final fitted pipeline is the selected training-only candidate, not a refit on combined train/validation data. TF-IDF learns its vocabulary and IDF from train only; validation uses transform only. Inputs are original article bodies, without concatenated labels, subjects, dates, titles or IDs. No stemming, stop-word removal or manual suspicious-word list was applied. Default word tokenisation retains tokens with at least two word characters; text is lowercased. `min_df=2`, `max_df=1.0`, L2 normalisation, smoothed IDF, no sublinear TF, float64 and a 100,000-feature cap are recorded in [configuration](../../../research/configs/baseline_v1.json). The unigram vocabulary contains 52,046 features; the selected unigram/bigram vocabulary reaches the cap.

Logistic regression uses the `liblinear` solver, L2-default regularisation, intercept, tolerance 0.0001, maximum 1,000 iterations and seed 42. The selected candidate converged in 8 iterations. Class weights are computed from training labels only. Numerical thread pools were limited to one thread. The fit/grid stage took about 36.9 seconds on the recorded local environment; this excludes data loading, artifact serialization and reload checks and is not an API latency benchmark. Runtime and per-candidate timings are in the metrics JSON.

## Interpretation and limitations

The selected classifier substantially beats the majority baseline on this validation split. Validation was also used to choose the configuration, so these are selection results and can be optimistic. They are not the final held-out estimate and do not justify a claim of 99% real-world misinformation detection.

ISOT's known source/style and topic differences remain relevant: lexical group separation prevents the audited duplicate leakage but does not turn this into a publisher-held-out or contemporary-news evaluation. Embedded source cues can remain in article text. Short-claim performance and semantic/paraphrase robustness have not been established. Keep returned probabilities labelled uncalibrated until the separate calibration assessment is completed.

## Artifacts and validation checks

- [Validation metrics and all trials](validation_metrics.json).
- [Validation predictions](validation_predictions.csv): IDs, labels, predictions and uncalibrated fake-class probabilities only; no article text.
- [Independent result checks](validation_checks.json): both confusion matrices, accuracy/macro F1, selected Brier score, probability/label agreement, convergence and grid ranking reconciled.
- [Model manifest](../../../artifacts/models/isot-tfidf-lr-v1/manifest.json): exact input/config/code/artifact checksums, class order, dependency versions and calibration/evaluation status.
- Ignored local fitted models: `artifacts/models/isot-tfidf-lr-v1/majority.joblib` and `tfidf_logistic_regression.joblib`. The latter contains the fitted vectoriser and classifier together.

Saved/loaded versions of both models reproduce all validation predictions and probabilities (absolute tolerance 1e-12). Fifteen offline unit tests passed, including hand-calculated metrics, validation-only vocabulary exclusion, holdout-loader rejection, runtime holdout access blocking and model round trips. Joblib/NumPy emitted an array-shape deprecation warning during unit-test reload; parity checks passed and no model candidate failed to converge.

## Reproduce

The baseline run used Python 3.14.2, NumPy 2.5.4, SciPy 1.17.0, scikit-learn 1.9.0, joblib 1.5.3 and threadpoolctl 3.6.0. [requirements.txt](../../../research/requirements.txt) pins these package versions. Existing prepared train/validation data and matching metadata must be present.

```powershell
python -m pip install -r research/requirements.txt
python -m unittest discover -s research/tests/unit -v
python research/train_baseline.py
```

The training command may replace the named baseline artifacts/reports for this run ID; use a separately versioned config/run directory for changed experiments. It cannot open calibration or test dataset files. No test-set metrics are included in these results.
