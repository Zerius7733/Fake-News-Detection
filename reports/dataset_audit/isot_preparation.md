# ISOT article preparation and split verification

Dataset version: `isot-article-v1`. The [reviewed quality policy](../../research/configs/isot_quality_policy.json) has been applied by [prepare_data.py](../../research/prepare_data.py), using [the versioned preparation configuration](../../research/configs/isot_preparation.json). The original policy document preserves its historical recommendation status; this run's metadata records it as applied. Raw files remain unchanged.

## Applied exclusions and deduplication

| Outcome | Raw records |
|---|---:|
| Original | 44,898 |
| Blank bodies excluded | 631 |
| Audited short-record IDs quarantined from article baseline | 500 |
| Cross-label transcript conflict quarantined | 2 |
| Reviewed broadcast promotions quarantined | 4 |
| Remaining excess normalised-body copies removed | 5,487 |
| Retained distinct article bodies | **38,274** |

Retained class counts: 17,086 fake and 21,188 real. Numeric encoding is `fake = 1`, `real = 0`. These preserve the dataset's class meaning, not independent verification of factual truth. Short-record quarantine is a snapshot-specific ID list, not a general restriction on short inputs.

## Saved grouped splits

| Split | Articles | Fake (1) | Real (0) | Indivisible groups |
|---|---:|---:|---:|---:|
| Train | 26,791 | 11,960 | 14,831 | 26,530 |
| Validation / tuning | 3,828 | 1,709 | 2,119 | 3,785 |
| Calibration | 3,828 | 1,709 | 2,119 | 3,793 |
| Test | 3,827 | 1,708 | 2,119 | 3,787 |
| Total | **38,274** | **17,086** | **21,188** | **37,895** |

Seed 42. Per-class targets use largest-remainder rounding of 70/10/10/10 percentages, so totals can differ by a record from independently rounded global ratios. Near-duplicate components are rebuilt after exclusions; singleton bodies are also groups. There are 368 multi-body components involving 747 retained bodies; the other 37,527 bodies are singletons. Group IDs are deterministic hashes of sorted normalised-body hashes.

Allocation is stratified by dataset class. Larger components are assigned first using seeded random choices weighted by remaining class capacity; singleton groups fill exact targets. Input group ordering does not change assignments. Groups that cannot fit the targets cause a failure rather than being divided. No vectoriser, feature selection, classifier, calibrator or model threshold was fitted during preparation.

This is a lexical-group-aware random evaluation protocol, not a source-held-out or chronological benchmark. Date strings are preserved for audit; parsed timestamps and publisher IDs remain null because their validity/availability was not established. Source/style shortcuts remain an important research limitation.

## Output files and provenance

Ignored article text outputs are `data/processed/isot-article-v1/{train,validation,calibration,test}.jsonl`. Every JSON line preserves `text_original` exactly and contains dataset/version, original/numeric label, input type and duplicate-group ID. Title, original subject and date are audit metadata only. The future classifier must consume **only `text_original`** as its input features; labels and metadata must not be concatenated into text.

Tracked artifacts:

- [Split manifest](../../artifacts/datasets/isot-article-v1/split_manifest.csv): retained record IDs, labels, normalised-body hashes, group IDs and split assignments; no article text.
- [Preparation manifest](../../artifacts/datasets/isot-article-v1/preparation_manifest.csv): one entry for every raw record, including exclusions/reasons and representative links for removed duplicates.
- [Metadata](../../artifacts/datasets/isot-article-v1/metadata.json): raw/audit/configuration/code checksums, label mapping, target counts, protocol, runtime and saved-output checksums.
- [Full verification](../../artifacts/datasets/isot-article-v1/verification.json) and [independent pairwise checks](isot_split_checks.json).

The preparation config pins the reviewed policy and audit-manifest checksums and rejects a changed raw snapshot. A different dataset download or changed audit policy needs an explicitly reviewed version/configuration change. Re-running preparation deterministically rewrites only its named generated outputs; unknown files in output directories cause a failure.

## Leakage checks: passed

- All 38,274 saved articles match eligible raw text/labels and expected manifest assignments.
- No record ID repeats within or across files; no normalised body repeats anywhere in the retained dataset. Exact-body copies therefore cannot cross splits either.
- All 37,895 groups occur in one split only, including transitive near-match chains.
- All 384 retained known near-match edges stay within a split.
- A fresh complete lexical threshold scan over the actual saved articles independently recovered 384 verified word-five-shingle Jaccard >= 0.80 pairs, with zero cross-split pairs.
- A separate saved-output check computed all six pairwise split intersections for IDs, normalised bodies and groups: all zero.
- Counts, class targets, exclusions and representative mappings reconcile; original raw SHA-256 values are unchanged.
- Eleven offline unit tests passed, covering grouping/rounding, repeatability, provenance, stale inputs, contradictory groups, corrupted outputs and the near-duplicate join.

These checks cover the declared equality/lexical-similarity rules, not all paraphrases, containment-only copies, source leakage or related events. No model results or short-claim performance are established by this preparation stage.

## Reproduce

Python 3.11+; standard library only. From the repository root, after downloading the checksum-matching raw files:

```powershell
python research/prepare_data.py --rescan-near-duplicates
python -m unittest discover -s research/tests/unit -v
```

To verify existing outputs without rewriting dataset files:

```powershell
python research/prepare_data.py --verify-only --rescan-near-duplicates
```

The full lexical scan can take a few minutes and substantial memory. Omitting `--rescan-near-duplicates` performs checksum/content/provenance/group and cached-edge checks but does not claim a fresh all-article scan. Verification writes its status artifact; failed checks raise an error.

Next, fit majority and TF-IDF/logistic-regression baselines using train data only. Select settings on validation, fit/evaluate calibration using the separate calibration protocol, and reserve test labels for the final frozen-model evaluation. Keep this split version fixed for model comparisons.
