# Experiment figures

Use this directory for experiment figures, grouped by versioned run ID.
Existing figures are byte-for-byte copies of completed experiment outputs:

| Figure here | Original recorded output |
|---|---|
| [Calibration reliability](isot-calibration-v1/reliability.png) | [Frozen calibration output](../metrics/isot-calibration-v1/reliability.png) |
| [Test reliability](isot-test-v1/test_reliability.png) | [Frozen test output](../metrics/isot-test-v1/test_reliability.png) |

Original files remain beside the metrics because completed scripts/manifests
refer to those locations and checksums. Do not rewrite historical provenance
or rerun evaluation just to reorganise outputs. These copies introduce no new
measurements. Future experiments should place figures here and record their
paths in their own new run metadata.
