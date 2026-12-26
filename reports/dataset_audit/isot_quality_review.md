# ISOT short-body and near-duplicate review

This follows the [initial audit](isot_audit.md). It recommends preparation rules for the checksum-identified raw snapshot; no raw records were changed, no cleaned dataset was written and no splits were assigned.

## Short bodies: quarantine from the complete-article baseline

The 500 nonblank records below 20 whitespace-delimited words are all in `Fake.csv`. They contain 359 distinct normalised bodies. Inspection found non-article content and short fragments rather than complete article bodies. Some contain meaningful assertions, but their source-derived article label cannot be assumed to establish the truthfulness of that isolated assertion. Keep these records available in raw data, but quarantine the audited IDs from the primary article training/evaluation corpus. Do not repurpose them as ground-truth short claims, and do not impose a universal 20-word minimum on product inputs or other datasets.

| Descriptive working bucket | Raw records | Distinct normalised bodies |
|---|---:|---:|
| URL only | 84 | 53 |
| Source credit / read-more pointer | 17 | 11 |
| Embedded script | 1 | 1 |
| Media/external-content teaser | 96 | 71 |
| Claim-like/headline fragment identified during review | 21 | 15 |
| Other commentary / incomplete fragment | 281 | 208 |
| Total | 500 | 359 |

These are descriptive triage buckets, produced by explicit heuristics and row-ID overrides for reviewed claim-like fragments, not a gold annotation set. Boundaries between a caption, opinion and claim are subjective; the exclusion recommendation is about suitability as complete articles, not political stance, tone or truth. The [short review manifest](isot_short_review.json) records every affected ID and group without storing article text. Its categories and exact rules can be reproduced with [the inspection script](../../research/inspect_isot_quality.py).

## Near-duplicate method and findings

Compared all 38,637 distinct nonblank normalised bodies across both classes. Normalise Unicode/case, tokenize into Unicode words while ignoring punctuation, and form sets of contiguous five-word shingles. Compare set Jaccard similarity (intersection divided by union), using 0.80 as a conservative split-grouping threshold. Bodies shorter than five tokens use a single whole-body token tuple.

A frequency-ordered prefix join and length bounds generate candidates over 64-bit shingle fingerprints; accepted pairs are verified with exact token-tuple sets. This is a threshold join over the fingerprint sets, not a sample or approximate LSH search. The algorithm matched brute-force results on synthetic fixtures and a real-data subset. All reported pairs were independently rechecked against exact token tuples. Cryptographic fingerprint collisions are a theoretical search limitation; paraphrases, low-overlap rewrites and one-sided containment are outside this lexical threshold's coverage.

| Measure | Result |
|---|---:|
| Verified pairs at Jaccard >= 0.80 | 387 |
| Pairs at >= 0.90 (subset of above) | 318 |
| Pairs at >= 0.95 (subset of above) | 288 |
| Pairs at exactly 1.00 (subset of above) | 269 |
| Cross-label pairs | 1 |
| Connected components with multiple distinct bodies | 371 |
| Distinct bodies in those components | 753 |
| Largest component | 4 distinct bodies |

Pair counts are not counts of records to remove. Existing exact-body duplicates were collapsed for this comparison, but their original record memberships are preserved in the [near-duplicate manifest](isot_near_duplicates.json). Some 1.00 matches differ only in punctuation/encoding. One pair joins two already flagged short bodies. Full counts and method metadata are in [the summary](isot_quality_summary.json).

### Reviewed examples and decisions

The content review covered boundary/high-similarity examples, exact-shingle matches and the cross-label match; it is not a manual truth audit of all 387 pairs. Representative IDs below are parsed-record indices, not physical CSV line numbers. Scores are rounded for display.

| Representative record IDs | Jaccard | Observation and recommendation |
|---|---:|---|
| `Fake.csv:10573`, `Fake.csv:10568` | 0.8015 | A newer introduction attached to substantially reused material. Keep eligible versions, group for splitting. |
| `Fake.csv:10673`, `Fake.csv:13101` | 0.8069 | Different news hooks with extensive reused background. Group, rather than infer that only one complete article is legitimate. |
| `True.csv:10480`, `True.csv:10671` | 0.8051 | Updated explanatory/factbox material. Keep distinct versions in one partition. |
| `True.csv:7009`, `True.csv:7000` | 0.9038 | Reporting changes from an expected appointment to a confirmed choice. Do not delete automatically based on high similarity. |
| `True.csv:5006`, `True.csv:4993` | 0.9546 | An event's schedule changed. Strong overlap does not mean the versions are interchangeable. |
| `True.csv:1159`, `True.csv:17093` | 1.0000 | Punctuation/encoding variation. Group with other content-equivalent versions. |
| `Fake.csv:10676`, `True.csv:3320` | 0.9460 | Substantially the same long prepared-testimony transcript, but opposite dataset labels. Quarantine both; do not select a label or claim independent factual verification. |
| `Fake.csv:22449`, `Fake.csv:22452` | 0.9080 | Broadcast promotions pointing to a player rather than news article bodies. Quarantine both and their normalised duplicates, `Fake.csv:23232` and `Fake.csv:23235`. |

The broadcast examples also show that a length threshold alone will not find every non-article record: these are 151/158-word promotional templates. These four IDs are confirmed examples; a comprehensive review of all longer promotional content is not claimed.

## Recommended preparation policy

1. Exclude all 631 whitespace-only bodies, with an explicit reason in a preparation manifest.
2. Quarantine all 500 short-record IDs documented above from the complete-article baseline. Preserve the raw records and their review decisions.
3. Quarantine both members of the cross-label transcript pair and the four reviewed broadcast-promotion records. Do not automatically relabel any of them.
4. Deduplicate remaining bodies using the initial audit's NFKC/casefold/whitespace equality, keeping the first eligible raw record in documented file/record order and preserving every original group membership. Recheck for conflicting labels before choosing representatives.
5. Keep distinct remaining near-match versions. Form connected components of verified >= 0.80 edges after exclusions, and assign each whole component to one split. Chaining is deliberately conservative: two endpoints need not directly meet the threshold. Do not interpret similarity as proof of the same factual claim or use a majority label to resolve conflicts.

The [versioned recommended policy](../../research/configs/isot_quality_policy.json) is explicitly marked `recommended_not_applied`. Its short-record scope references the tracked ID manifest, preventing a newly introduced generic length rule. Near-duplicate grouping is a leakage-control recommendation; evaluate its partition feasibility before freezing the protocol. Source/date/topic leakage remains a separate question.

### Projected outcome

| Step | Records |
|---|---:|
| Original raw records | 44,898 |
| Quarantined/excluded raw records (631 + 500 + 2 + 4) | 1,137 |
| Eligible raw records before deduplication | 43,761 |
| Remaining normalised duplicate excess | 5,487 |
| Distinct eligible article bodies | **38,274** |
| Fake / real | **17,086 / 21,188** |
| Fake / real share | **44.64% / 55.36%** |

After exclusions there are 384 verified near-match edges joining 747 distinct bodies in 368 multi-body components, with no cross-label components remaining under this threshold. The largest remains four bodies. Keep the singleton bodies as independent split groups as well. These are projected counts, not a completed split or proof of a leakage-free corpus. See [machine-readable recommended counts](isot_recommended_counts.json).

### Reproduce and validate

From the repository root:

```powershell
python research/inspect_isot_quality.py
python -m unittest discover -s research/tests/unit -p test_quality_audit.py -v
```

The scan uses Python 3.11+ standard-library modules only and can take a few minutes and substantial memory. It produces the short-review, pair/membership and quality-summary JSON files. Recommendation config, Markdown review and recommendation-count projection are review artifacts; rerunning the scan does not apply the recommendations or regenerate the curated policy. Raw-file checksums still match the original audit. No text was copied into tracked manifests. The four helper/algorithm tests passed; see the [validation record](isot_quality_validation.json) for independent actual-data reconciliation.
