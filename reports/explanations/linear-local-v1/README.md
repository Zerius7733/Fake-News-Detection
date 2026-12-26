# Frozen local explanation verification

The local explanation layer is implemented in [research/explain.py](../../../research/explain.py), with [contract and usage documentation](../../../docs/explanations.md). It uses the existing `isot-tfidf-lr-sigmoid-v1` artifact and matching uncalibrated pipeline without retraining, threshold tuning or corpus access.

## Verified behaviour

- Thirty-three offline unit tests passed, including hand-controlled coefficient arithmetic, positive/negative class orientation, honest omitted-feature totals, sigmoid class flips, repeated/overlapping phrases, emoji/code-point offsets, Unicode fallback, zero-feature/zero-weight states, no refits and model drift detection.
- [Production-artifact checks](verification.json) passed on six authored synthetic strings. These cover ordinary article-like text, sensational wording, repeated phrases with an emoji, Unicode token-alignment fallback, an out-of-vocabulary string and an experimental claim.
- All predictions and class probabilities match direct inference from the saved calibrated artifact. Each selected term's contribution matches the independently computed TF-IDF value times frozen coefficient. Intercept plus all contributions reconstructs the raw score; the maximum observed absolute residual is approximately 2.22e-16.
- All available occurrences match exact original-text slices and actual analyzer multiplicities. Display highlights do not overlap, and changing the display count does not change the score.
- Original model and provenance-file checksums are unchanged. Runtime fitting methods were blocked during production examples. The raw/processed dataset file guard was enabled; no dataset file, including test, was reopened.

These are implementation-fidelity checks, not new classification benchmarks or factual-verification tests. [examples.json](examples.json) contains the authored input strings and actual frozen-model responses, with no ground-truth labels. They are separate from the dataset and must not be treated as labelled news examples.

## Example from the actual artifact

Synthetic input:

> The committee published its report after reviewing the available evidence. Officials said further research is needed.

The frozen model returns **Likely reliable**, with estimated calibrated real-class probability **58.35%**, and the fixed recommendation **Further verification required**. Selected local values include:

| Feature | Contribution to raw fake-class log-odds | Supports |
|---|---:|---|
| said | -1.51809 | Real |
| its | -0.42451 | Real |
| committee | -0.28726 | Real |
| the | +0.40329 | Fake |
| is | +0.40256 | Fake |
| report after | +0.04026 | Fake |

These values are associations in this specific fitted model/input, not indications that those words establish reliability or misinformation. The `the` feature occurs twice; its document-level total must not be counted twice from the highlight references. The full output reports all active contributions (including omitted ranked terms), intercept and calibration mapping separately.

## Reproduce

With the existing baseline dependencies and checksum-matching local model artifacts:

```powershell
python -m unittest discover -s research/tests/unit -v
python research/verify_explanations.py
python research/explain.py --text "The committee published its report after reviewing the available evidence. Officials said further research is needed."
```

The verification command regenerates only these synthetic example/check files. The inference CLI prints JSON without automatically saving user text. There is no new trained-model artifact, new calibration or test-based parameter choice. Contribution rank is a presentation of existing weights and the submitted vector.
