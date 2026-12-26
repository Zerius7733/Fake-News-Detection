# Dataset card: ISOT article baseline v1

## Intended use

English-language binary classification of article body text for an explainable research prototype. Local prepared dataset version: `isot-article-v1`; this is not an upstream ISOT release identifier. Claims remain accepted in the planned product, but this article corpus does not validate claim classification. Baseline selection, sigmoid calibration and a separate frozen test comparison are complete; [model details](model-card.md) distinguish these stages. Test results are reporting evidence and must not be reused for tuning.

## Source and labels

User-supplied `Fake.csv` and `True.csv`, attributed to the University of Victoria ISOT research group. See [data/README.md](../data/README.md) for official source/download links, exact file sizes and SHA-256 values. Download date/upstream version were not supplied. Applicable use/redistribution terms still require confirmation before distributing data; raw and prepared article text are ignored by Git.

Labels come from file membership: `Fake.csv` becomes `label_original: fake`, `label_binary: 1`; `True.csv` becomes `real`, `0`. Real articles originate from Reuters and fake articles from outlets flagged as unreliable according to the source documentation. Do not interpret these as fact-checked truth labels for every individual article or extracted sentence. User-facing labels must retain this limitation.

## Preparation and split protocol

Of 44,898 raw records, 1,137 blank/short/conflicting-label/non-article records are excluded or quarantined and 5,487 further normalised-body copies are removed, leaving 38,274 bodies (17,086 fake; 21,188 real). These are sequential, non-overlapping counts. See the [preparation report](../reports/dataset_audit/isot_preparation.md) for the reviewed policy, detailed tables, retained near-match groups, commands and leakage checks.

Train/validation/calibration/test contain 26,791 / 3,828 / 3,828 / 3,827 articles. Seed 42 and per-class largest-remainder 70/10/10/10 targets are frozen in [configuration](../research/configs/isot_preparation.json). Exact/normalised copies are deduplicated; retained word-five-shingle Jaccard >= 0.80 near matches are grouped transitively and cannot cross splits. This is not an official ISOT benchmark split, a time holdout or a publisher holdout.

## Data fields and feature restrictions

Processed JSONL records contain `record_id`, `dataset_id`, `dataset_version`, `input_type`, `text_original`, `title_original`, `label_original`, `label_binary`, `source_id`, `published_at`, `date_original`, `subject_original` and `duplicate_group_id`. `input_type` is `article`. `source_id` and `published_at` are null rather than guessed; original date strings are preserved unparsed.

Use `text_original` alone as classifier input. Other fields serve as targets or provenance/audit metadata. In particular, subjects are disjoint between classes and must not become predictive features. Preparation fitted no learned preprocessing; the baseline's TF-IDF vocabulary/IDF is fitted on train only. Text is retained verbatim so later explanations can refer to the original submission consistently.

## Limitations and remaining review

- Source/style, topic and historical-period biases can produce optimistic scores on random held-out articles. This split protocol does not establish generalisation to contemporary/unfamiliar publishers.
- Lexical equality and >= 0.80 shingle similarity checks do not exhaust paraphrases, substantially rewritten versions, one-sided containment or every related event.
- The specific short/non-article records and cross-label transcript pair are quarantined; this is not an exhaustive manual review of all longer content or all labels.
- Full date validation, upstream licence clarification, compatible claim-data selection and any stronger source/time evaluation remain outstanding.
- Baseline classification was selected on validation. Sigmoid calibration was fitted on calibration and assessed with grouped OOF predictions; frozen models were subsequently evaluated on the test split without tuning. See the [model card](model-card.md). Broader generalisation, model explanation quality and acceptable deployment latency remain unestablished. Preparation checks alone do not establish model reliability.
