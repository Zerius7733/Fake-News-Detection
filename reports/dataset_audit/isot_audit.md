# ISOT dataset audit

Audit of the supplied `data/raw/isot/Fake.csv` and `True.csv` before preparation or splitting. Raw contents were not changed. Results refer to the exact SHA-256 snapshots recorded in [data/README.md](../../data/README.md) and [the machine-readable report](isot_audit.json).

## Record counts and class balance

| Dataset class | Raw records | Raw share | Blank bodies | Nonblank records | Normalised duplicate excess | Provisionally retained | Retained share |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fake | 23,481 | 52.30% | 630 | 22,851 | 5,403 | 17,448 | 45.16% |
| Real | 21,417 | 47.70% | 1 | 21,416 | 227 | 21,189 | 54.84% |
| Total | 44,898 | 100% | 631 | 44,267 | 5,630 | 38,637 | 100% |

The provisional scenario excludes blank bodies, excludes all cross-label normalised-body conflict groups (none found), and keeps one record per remaining normalised body. It is a count projection, not a saved cleaned dataset or an approved final preparation policy. Class balance remains reasonably close after this filtering; do not oversample or delete records merely to force equal classes. Evaluate any class weighting using training/tuning data.

## Missing values and CSV structure

- Both headers are exactly `title,text,subject,date`.
- All 44,898 parsed records have four fields; no malformed-width records were found and strict CSV parsing completed successfully.
- All 631 missing bodies contain whitespace only; zero are literal empty strings. A parser that checks only empty strings will miss these unusable bodies.
- No empty/whitespace-only titles, subjects or dates were found. This does not validate date formats or the semantic correctness of those fields.
- No nonblank bodies consisting solely of `nan`, `null`, `none`, `n/a` or `na` were found after normalisation. This is a narrow placeholder check, not proof every remaining body is a usable article.

## Duplicates

| Comparison | Duplicate groups | Records belonging to those groups | Excess records beyond one per group |
|---|---:|---:|---:|
| Exact full row (all four decoded fields, including blank-body rows) | 196 | 405 | 209 |
| Exact nonblank body | 5,138 | 10,761 | 5,623 |
| Normalised nonblank body | 5,139 | 10,769 | 5,630 |

Normalisation means Unicode NFKC, case folding, collapsing whitespace and trimming. It preserves punctuation; it is equality after normalisation, not fuzzy or semantic near-duplicate detection. Counts refer to parsed field values, not raw CSV byte formatting. SHA-256 keys identify the compared contents. Blank bodies are excluded from body duplicate counts so they do not become one misleading giant article group.

The duplicate measures overlap and must not be added together. Deduplicating full rows alone would miss many repeated bodies whose title, date or topic differs. No nonblank exact/normalised body appears under both classes. Normalisation identifies seven additional excess copies beyond exact-body matching. Actual near-duplicates, syndicated updates, and related stories have not yet been assessed.

The [issue manifest](isot_issues.json) records blank/short record IDs and normalised duplicate-group membership without copying article text. IDs are `isot:<filename>:<1-based parsed data record>`; headers are excluded, and these are not physical line numbers because CSV text can span multiple lines. These IDs depend on the checksum-identified raw snapshot.

## Additional split-relevant observations

| Length statistic (nonblank bodies) | Fake | Real |
|---|---:|---:|
| Median whitespace-delimited words | 369 | 359 |
| 95th percentile words (nearest rank) | 938 | 894 |
| Maximum words | 8,135 | 5,172 |
| Bodies below 20 words | 500 | 0 |

The 500 short nonblank fake records are flags for inspection, not automatically invalid examples or a proposed product minimum length. Inspect their content types before choosing an exclusion rule. Word counts are simple whitespace counts, not transformer token counts.

Topic values are disjoint across classes: fake records use `News`, `politics`, `Government News`, `left-news`, `US_News`, `Middle-east`; real records use `politicsNews`, `worldnews`. Using the subject field as a feature would reveal the dataset class in this snapshot. Keep subject as audit metadata only, consistent with the body-text baseline. This audit does not establish source-independent or modern-news performance; embedded source/style shortcuts still need review.

## Decision before splitting

Do not randomly split the untouched CSVs. First document and implement blank-body exclusions and a duplicate policy, then ensure duplicate groups cannot cross training/tuning/calibration/test partitions. Prefer one representative per same-label normalised body for the initial baseline, retaining provenance/group membership in the preparation manifest. Inspect the short-body flags and run a documented near-duplicate assessment before freezing the splits. Confirm source/date metadata suitability before promising grouped or chronological evaluation; this audit did not validate those fields.

No numerical label encoding, split assignments, cleaning outputs, sampling or model training was performed. The primary dataset is still subject to the broader provenance/licence and label-suitability review in the project plan.

## Reproduce

From the repository root, using Python 3.11 or later (standard library only):

```powershell
python research/audit_isot.py
```

The command writes `reports/dataset_audit/isot_audit.json` and `isot_issues.json`; it reads raw files without modifying them and verifies each raw checksum is stable during the audit. The Markdown interpretation is maintained separately. Independent CSV counts, set-based exact/normalised duplicate checks, class/issue reconciliation, Unicode/group-summary checks and raw checksum verification passed for this run. No splits or processed data were created.
