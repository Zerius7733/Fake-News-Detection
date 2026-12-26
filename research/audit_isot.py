"""Audit ISOT CSVs without modifying data or creating splits (standard library only)."""

import argparse
import csv
import hashlib
import json
import statistics
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path


FIELDS = ["title", "text", "subject", "date"]
FILES = [("Fake.csv", "fake"), ("True.csv", "real")]


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalise(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def duplicate_summary(groups):
    duplicates = [members for members in groups.values() if len(members) > 1]
    return {
        "unique_groups": len(groups),
        "duplicate_groups": len(duplicates),
        "records_in_duplicate_groups": sum(map(len, duplicates)),
        "excess_records": sum(len(members) - 1 for members in duplicates),
        "cross_label_groups": sum(len({m["label"] for m in group}) > 1 for group in duplicates),
    }


def length_summary(values):
    if not values:
        return None
    ordered = sorted(values)
    return {
        "min": ordered[0],
        "median": statistics.median(ordered),
        "p95_nearest_rank": ordered[max(0, (95 * len(ordered) + 99) // 100 - 1)],
        "max": ordered[-1],
    }


def audit(raw_dir):
    csv.field_size_limit(16 * 1024 * 1024)
    exact_bodies, normalised_bodies, full_rows = (defaultdict(list) for _ in range(3))
    counts, missing, placeholders, subjects, blank_body_types = {}, {}, {}, {}, {}
    empty_records, malformed, short_records = [], [], []
    lengths, file_info = {}, {}
    for filename, label in FILES:
        path = raw_dir / filename
        file_info[filename] = {"bytes": path.stat().st_size, "sha256": checksum(path)}
        counts[label] = 0
        missing[label] = Counter({field: 0 for field in FIELDS})
        placeholders[label] = Counter()
        blank_body_types[label] = {"empty_string": 0, "whitespace_only": 0}
        subjects[label] = Counter()
        characters, words = [], []
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            if next(reader) != FIELDS:
                raise ValueError(f"Unexpected header in {filename}")
            for number, values in enumerate(reader, start=1):
                counts[label] += 1
                record = {"id": f"isot:{filename}:{number}", "label": label}
                if len(values) != len(FIELDS):
                    malformed.append({**record, "field_count": len(values)})
                    continue
                row = dict(zip(FIELDS, values))
                for field, value in row.items():
                    if not value.strip():
                        missing[label][field] += 1
                text = row["text"]
                normalised = normalise(text)
                subjects[label][row["subject"]] += 1
                full_rows[fingerprint(json.dumps(values, ensure_ascii=False))].append(record)
                if not normalised:
                    blank_body_types[label]["empty_string" if text == "" else "whitespace_only"] += 1
                    empty_records.append(record)
                    continue
                if normalised in {"nan", "null", "none", "n/a", "na"}:
                    placeholders[label][normalised] += 1
                characters.append(len(text))
                words.append(len(text.split()))
                if len(text.split()) < 20:
                    short_records.append(record)
                exact_bodies[fingerprint(text)].append(record)
                normalised_bodies[fingerprint(normalised)].append(record)
        lengths[label] = {
            "characters_nonempty": length_summary(characters),
            "whitespace_words_nonempty": length_summary(words),
            "nonempty_bodies_under_20_words": sum(r["label"] == label for r in short_records),
        }
        if file_info[filename]["sha256"] != checksum(path):
            raise RuntimeError(f"Input changed during audit: {filename}")

    cross_label = {
        key: members for key, members in normalised_bodies.items()
        if len({r["label"] for r in members}) > 1
    }
    retained = Counter()
    excluded_conflicts = Counter()
    duplicate_excess = Counter()
    for members in cross_label.values():
        excluded_conflicts.update(r["label"] for r in members)
    for key, members in normalised_bodies.items():
        if key in cross_label:
            continue
        retained[members[0]["label"]] += 1
        duplicate_excess[members[0]["label"]] += len(members) - 1
    total = sum(counts.values())
    report = {
        "audit_script_sha256": checksum(Path(__file__)),
        "files": file_info,
        "definitions": {
            "record_id": "isot:<filename>:<1-based parsed data record, excluding header>; not physical CSV line",
            "missing": "Empty or whitespace-only field; literal NA-like strings counted separately, not auto-null",
            "exact_full_row": "Identical decoded title/text/subject/date values; across both files",
            "exact_body": "Identical decoded nonempty body, including case and whitespace; across both files",
            "normalised_body": "Unicode NFKC, casefold, collapse Unicode whitespace and trim; nonempty bodies only",
            "duplicate_excess": "Sum(group size - 1); number removable by keeping one per group, not all duplicate-group members",
            "near_duplicates": "Not assessed: normalised equality is not fuzzy/semantic similarity",
            "short_text": "Fewer than 20 whitespace-delimited words is an audit flag, not an exclusion rule",
        },
        "total_records": total,
        "class_counts": counts,
        "class_percentages": {key: round(value / total * 100, 4) for key, value in counts.items()},
        "missing_fields_by_class": missing,
        "blank_body_types_by_class": blank_body_types,
        "literal_placeholder_bodies_by_class": placeholders,
        "malformed_records": len(malformed),
        "exact_full_row_duplicates": duplicate_summary(full_rows),
        "exact_nonempty_body_duplicates": duplicate_summary(exact_bodies),
        "normalised_nonempty_body_duplicates": duplicate_summary(normalised_bodies),
        "body_duplicates_by_class": {
            label: {
                kind: duplicate_summary({key: [r for r in members if r["label"] == label]
                                         for key, members in groups.items()
                                         if any(r["label"] == label for r in members)})
                for kind, groups in [("exact", exact_bodies), ("normalised", normalised_bodies)]
            } for _, label in FILES
        },
        "lengths_by_class": lengths,
        "subjects_by_class": subjects,
        "provisional_filter_scenario": {
            "policy": "Exclude malformed/blank bodies and every normalised cross-label-conflict group; keep first record of each remaining normalised body. Counts only; no data removed or split.",
            "conflicting_records_excluded_by_class": dict(excluded_conflicts),
            "same_label_duplicate_excess_by_class": dict(duplicate_excess),
            "retained_by_class": dict(retained),
            "retained_total": sum(retained.values()),
            "retained_percentages": {key: round(value / sum(retained.values()) * 100, 4)
                                     for key, value in retained.items()} if retained else {},
        },
    }
    issues = {
        "empty_body_records": empty_records,
        "malformed_records": malformed,
        "short_nonempty_body_records": short_records,
        "normalised_duplicate_groups": [
            {"body_sha256": key, "cross_label": key in cross_label, "records": members}
            for key, members in sorted(normalised_bodies.items()) if len(members) > 1
        ],
    }
    return report, issues


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=root / "data/raw/isot")
    parser.add_argument("--output-dir", type=Path, default=root / "reports/dataset_audit")
    args = parser.parse_args()
    report, issues = audit(args.raw_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, payload in [("isot_audit.json", report), ("isot_issues.json", issues)]:
        (args.output_dir / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Reports saved to {args.output_dir}")


if __name__ == "__main__":
    main()
