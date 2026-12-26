# Project datasets

Keep original downloaded data in `raw/` and generated cleaned records/splits in `processed/`. Both directories are ignored by Git. This README is tracked; dataset text and large archives must not be committed.

## ISOT article dataset

- Publisher: Information Security and Object Technology (ISOT) Research Group, University of Victoria.
- Official source and download: [Fake News Detection Datasets](https://onlineacademiccommunity.uvic.ca/isot/2022/11/27/fake-news-detection-datasets/).
- Documentation: [ISOT dataset description](https://onlineacademiccommunity.uvic.ca/isot/wp-content/uploads/sites/7295/2023/02/ISOT_Fake_News_Dataset_ReadMe.pdf).
- Local provenance: the user supplied extracted `News-_dataset/Fake.csv` and `News-_dataset/True.csv`. These were moved unchanged into `data/raw/isot/`; download date and upstream release version were not supplied. Checksums below identify the exact local files.

### Obtain the files

1. Open the official source page and read its dataset description and applicable usage terms. Public download access does not by itself establish unrestricted redistribution permission; no explicit licence has been verified for these local files.
2. Use the page's ISOT dataset download link and extract the archive.
3. Place `Fake.csv` and `True.csv` directly inside `data/raw/isot/`.
4. Compare checksums if reproducing this exact local snapshot. If an upstream download differs, record its provenance/checksums and audit it before treating it as the same dataset version.

```text
data/
├── README.md
├── raw/
│   └── isot/
│       ├── Fake.csv
│       └── True.csv
└── processed/          # Generated outputs; preserve originals above
```

Empty ignored directories do not appear in a fresh Git clone; recreate them when downloading or processing data.

### Local file inventory

Both files have the observed CSV header `title,text,subject,date`. Dataset labels are implicit in the filename: `Fake.csv` is the dataset's fake class and `True.csv` its real class. The `subject` column is a topic, not the prediction target. Binary numeric encoding and user-facing label mapping must be recorded during preparation rather than assumed from a column value.

| File | Bytes | SHA-256 |
|---|---:|---|
| `Fake.csv` | 62,789,876 | `bebf8bcfe95678bf2c732bf413a2ce5f621af0102c82bf08083b2e5d3c693d0c` |
| `True.csv` | 53,582,940 | `ba0844414a65dc6ae7402b8eee5306da24b6b56488d6767135af466c7dcb2775` |

Verify on Windows from the repository root:

```powershell
Get-FileHash -LiteralPath data/raw/isot/Fake.csv,data/raw/isot/True.csv -Algorithm SHA256
```

### Preparation and limitations

The original description identifies Reuters as the source of real articles and websites flagged as unreliable as sources of fake articles, predominantly political/world news from 2016–2017. These labels are not proof of individual factual verification of every article. Source/style shortcuts and topic/time bias must be investigated before making generalisation claims.

Current status: files organised and unchanged contents verified by SHA-256. The [initial dataset audit](../reports/dataset_audit/isot_audit.md) found 44,898 records, 631 whitespace-only bodies and 5,630 excess normalised-body duplicates among nonblank records, with no exact/normalised cross-label body conflicts. Excluding blanks and keeping one copy per normalised body would retain 38,637 records (17,448 fake; 21,189 real).

The [follow-up quality review](../reports/dataset_audit/isot_quality_review.md) inspected the 500 short records and found 387 lexical near-match pairs, including one cross-label transcript conflict. Its recommendation has now been applied through [the preparation configuration](../research/configs/isot_preparation.json): quarantine the short records, the conflicting pair and four verified broadcast promotions; deduplicate normalised bodies; group retained near matches within splits. The original [policy](../research/configs/isot_quality_policy.json) retains its historical recommendation status; run metadata records application.

Prepared version `isot-article-v1` contains 38,274 distinct bodies (17,086 fake; 21,188 real). Seed-42 grouped train/validation/calibration/test files under `data/processed/isot-article-v1/` contain 26,791 / 3,828 / 3,828 / 3,827 articles. All 384 retained lexical near-match pairs stayed within their split in a fresh saved-output scan; record, normalised-body and group intersections were zero across all six split pairs. See the [preparation report](../reports/dataset_audit/isot_preparation.md), [metadata](../artifacts/datasets/isot-article-v1/metadata.json) and [dataset card](../docs/dataset-card.md). Semantic/containment duplicates, wider non-article content, date validity, broader label/licence suitability and model quality remain separate review tasks. This article corpus does not establish short-claim performance.

Run `python research/prepare_data.py --rescan-near-duplicates` to reproduce preparation and full verification; use `--verify-only --rescan-near-duplicates` to check saved outputs without rewriting them. Config/audit/raw checksums guard against silently changing the frozen protocol. Numeric labels are `fake = 1`, `real = 0`; only `text_original` is a model input. Validation is for tuning, calibration for the separate calibration procedure, and test for final frozen-model evaluation.

Reproduce the initial counts with `python research/audit_isot.py` and the lexical near-duplicate/short-body scan with `python research/inspect_isot_quality.py` from the repository root (Python 3.11+, standard library only). Reports and ID-only manifests are tracked outside ignored data directories. The lexical near-match audit is separate from normalised equality and does not establish semantic equivalence or exhaustive duplicate recall.

Next, follow [PROJECT_PLAN.md](../PROJECT_PLAN.md), especially the dataset preparation gate and split/calibration protocol. Use article body `text` for the initial baseline; retain titles and metadata for audit without silently adding them as model inputs. Never edit the raw files in place. Write derived data to `data/processed/`, and track preparation configuration, split identifiers, checksums and audit reports outside ignored directories under the planned `research/configs/`, `artifacts/`, `reports/` and `docs/` paths. Do not publish raw text through those manifests/reports.

For academic attribution, the official description lists Ahmed, Traore and Saad's 2017 work, "Detection of Online Fake News Using N-Gram Analysis and Machine Learning Techniques", and their 2018 work, "Detecting opinion spams and fake news using text classification". Consult the original publication records when preparing the bibliography.
