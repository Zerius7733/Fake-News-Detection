"""Prepare policy-filtered ISOT article splits and verify their saved contents (Python 3.11+)."""

import argparse
import csv
import json
import platform
import random
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from audit_isot import FIELDS, FILES, checksum, fingerprint, normalise
from inspect_isot_quality import components, hashed_shingles, shingle_strings, similarity_pairs

SPLITS = ("train", "validation", "calibration", "test")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inside(root, relative):
    path = (root / relative).resolve()
    require(path.is_relative_to(root.resolve()) and path != root.resolve(), f"Path outside workspace: {relative}")
    return path


def integer_targets(count, percentages):
    require(set(percentages) == set(SPLITS), "Exactly four named splits are required")
    require(all(type(v) is int and v > 0 for v in percentages.values()) and sum(percentages.values()) == 100,
            "Split percentages must be positive integers summing to 100")
    result = {split: count * percentages[split] // 100 for split in SPLITS}
    order = sorted(SPLITS, key=lambda split: (-(count * percentages[split] % 100), SPLITS.index(split)))
    for split in order[:count - sum(result.values())]:
        result[split] += 1
    require(all(result.values()), "Too few records to populate every class/split")
    return result


def allocate_groups(groups, percentages, seed):
    """Randomised whole-group assignment followed by singleton filling; exact class targets."""
    assignments, targets = {}, {}
    for label in sorted({group["label"] for group in groups}):
        subset = [group for group in groups if group["label"] == label]
        targets[label] = integer_targets(sum(len(group["members"]) for group in subset), percentages)
        remaining = targets[label].copy()
        rng = random.Random(f"{seed}:{label}")
        ordered = sorted(subset, key=lambda group: group["id"])
        rng.shuffle(ordered)
        ordered.sort(key=lambda group: -len(group["members"]))
        for group in ordered:
            size = len(group["members"])
            choices = [split for split in SPLITS if remaining[split] >= size]
            require(bool(choices), f"Cannot fit group of {size} into class targets; revise protocol")
            ticket = rng.randrange(sum(remaining[split] for split in choices))
            for split in choices:
                if ticket < remaining[split]:
                    assignments[group["id"]] = split
                    remaining[split] -= size
                    break
                ticket -= remaining[split]
        require(not any(remaining.values()), "Class targets could not be filled")
    return assignments, targets


def load_source(root, config):
    for relative, expected in config["required_input_sha256"].items():
        require(checksum(inside(root, relative)) == expected, f"Stale or changed audit input: {relative}")
    policy = read_json(inside(root, config["quality_policy"]))
    summary = read_json(inside(root, config["quality_summary"]))
    require(policy["exclude_blank_bodies"] is True, "Unsupported blank-body policy")
    require(policy["near_duplicates"]["word_shingle_size"] == 5 and
            policy["near_duplicates"]["jaccard_threshold"] == .8, "Unsupported duplicate method")
    require(config["label_mapping"] == {"real": 0, "fake": 1}, "Unsupported label mapping")
    short = read_json(inside(root, policy["quarantine_short_records_manifest"]))
    near = read_json(inside(root, policy["near_duplicates"]["manifest"]))
    quarantines = {}
    for group in short:
        for record in group["records"]:
            quarantines[record["id"]] = "reviewed_short_non_article_body"
    for record in policy["reviewed_record_quarantine"]:
        require(record["id"] not in quarantines, "Overlapping quarantine decisions")
        quarantines[record["id"]] = record["reason"]
    csv.field_size_limit(16 * 1024 * 1024)
    records, bodies, ledger = {}, {}, []
    raw_hashes = {}
    for filename, label in FILES:
        path = inside(root, config["raw_directory"]) / filename
        raw_hashes[filename] = checksum(path)
        require(raw_hashes[filename] == policy["snapshot"][filename] == summary["input_files"][filename]["sha256"],
                f"Raw dataset checksum differs: {filename}")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            require(next(reader) == FIELDS, f"Unexpected header: {filename}")
            for number, values in enumerate(reader, 1):
                require(len(values) == len(FIELDS), f"Malformed CSV record: {filename}:{number}")
                row = dict(zip(FIELDS, values))
                record_id = f"isot:{filename}:{number}"
                body = normalise(row["text"])
                body_hash = fingerprint(body) if body else ""
                records[record_id] = {**row, "id": record_id, "label": label, "body_sha256": body_hash}
                entry = {"record_id": record_id, "label_original": label, "body_sha256": body_hash,
                         "status": "", "reason": "", "representative_id": ""}
                ledger.append(entry)
                if not body or record_id in quarantines:
                    entry.update(status="excluded", reason="blank_body" if not body else quarantines[record_id])
                else:
                    group = bodies.setdefault(body_hash, [])
                    if group:
                        entry.update(status="duplicate", reason="normalised_body_duplicate", representative_id=group[0])
                    else:
                        entry.update(status="retained", representative_id=record_id)
                    group.append(record_id)
    require(set(quarantines) <= set(records), "Quarantine references unknown records")
    for members in bodies.values():
        require(len({records[i]["label"] for i in members}) == 1, "Unresolved normalised-body label conflict")
    # Bind every cached document to this exact raw snapshot, not just an arbitrary pair index.
    require([doc["index"] for doc in near["documents"]] == list(range(len(near["documents"]))), "Invalid audit indices")
    audited_ids = set()
    for doc in near["documents"]:
        for member in doc["records"]:
            i = member["id"]
            require(i in records and i not in audited_ids, "Unknown or repeated audit member")
            require(records[i]["body_sha256"] == doc["body_sha256"] and records[i]["label"] == member["label"],
                    "Audit member content/label mismatch")
            audited_ids.add(i)
    require(audited_ids == {i for i, row in records.items() if row["body_sha256"]}, "Audit omits nonblank records")
    eligible = {doc["index"]: doc["body_sha256"] for doc in near["documents"] if doc["body_sha256"] in bodies}
    edges = []
    for pair in near["pairs"]:
        a, b = pair["a"], pair["b"]
        require(a != b and a in range(len(near["documents"])) and b in range(len(near["documents"])), "Invalid pair")
        require(.8 - 1e-10 <= pair["jaccard"] <= 1, "Pair below grouping threshold")
        if a in eligible and b in eligible:
            edges.append((a, b))
    connected = components(len(near["documents"]), edges)
    multi_members = {i for group in connected for i in group}
    index_groups = connected + [[i] for i in sorted(eligible) if i not in multi_members]
    groups = []
    for indices in index_groups:
        hashes = sorted(eligible[i] for i in indices)
        members = [bodies[key][0] for key in hashes]
        labels = {records[i]["label"] for i in members}
        require(len(labels) == 1, "Unresolved near-duplicate group label conflict")
        groups.append({"id": "isot-g:" + fingerprint("\n".join(hashes)), "label": labels.pop(), "members": members})
    retained_counts = Counter(records[members[0]]["label"] for members in bodies.values())
    require(dict(retained_counts) == config["expected_retained_by_class"], "Prepared class counts differ from reviewed policy")
    require(sum(len(group["members"]) for group in groups) == len(bodies), "Grouping lost or repeated bodies")
    return records, ledger, groups, near, eligible, raw_hashes


def make_plan(root, config):
    records, ledger, groups, near, eligible, hashes = load_source(root, config)
    assignments, targets = allocate_groups(groups, config["split_percentages"], config["seed"])
    split_rows = []
    for group in groups:
        for record_id in group["members"]:
            row = records[record_id]
            split_rows.append({"record_id": record_id, "label_binary": config["label_mapping"][row["label"]],
                               "body_sha256": row["body_sha256"], "duplicate_group_id": group["id"],
                               "split": assignments[group["id"]]})
    split_rows.sort(key=lambda row: row["record_id"])
    return records, ledger, groups, split_rows, targets, near, eligible, hashes


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def prepare(root, config_path, config, plan):
    records, ledger, groups, split_rows, targets, near, eligible, hashes = plan
    processed = inside(root, config["processed_directory"])
    manifests = inside(root, config["manifest_directory"])
    require(processed != manifests and not processed.is_relative_to(manifests) and not manifests.is_relative_to(processed),
            "Data and manifest directories must be separate")
    for directory, known in [(processed, {f"{s}.jsonl" for s in SPLITS}),
                             (manifests, {"split_manifest.csv", "preparation_manifest.csv", "metadata.json", "verification.json"})]:
        if directory.exists():
            require(not (set(p.name for p in directory.iterdir()) - known), f"Unrecognised existing output files: {directory}")
        directory.mkdir(parents=True, exist_ok=True)
    for split in SPLITS:
        with (processed / f"{split}.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
            for entry in split_rows:
                if entry["split"] != split:
                    continue
                row = records[entry["record_id"]]
                output = {"record_id": row["id"], "dataset_id": config["dataset_id"],
                          "dataset_version": config["dataset_version"], "input_type": "article",
                          "text_original": row["text"], "title_original": row["title"],
                          "label_original": row["label"], "label_binary": entry["label_binary"],
                          "source_id": None, "published_at": None, "date_original": row["date"],
                          "subject_original": row["subject"], "duplicate_group_id": entry["duplicate_group_id"]}
                stream.write(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n")
    write_csv(manifests / "split_manifest.csv", split_rows)
    write_csv(manifests / "preparation_manifest.csv", ledger)
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    output_files = [processed / f"{s}.jsonl" for s in SPLITS] + [manifests / "split_manifest.csv", manifests / "preparation_manifest.csv"]
    metadata = {
        "dataset_id": config["dataset_id"], "dataset_version": config["dataset_version"],
        "applied_quality_policy": config["quality_policy"], "policy_status_for_this_run": "applied",
        "seed": config["seed"], "split_percentages": config["split_percentages"], "class_targets": targets,
        "protocol": config["protocol"], "label_mapping": config["label_mapping"],
        "model_input": "text_original only; other fields are targets or audit metadata, not features",
        "unavailable_metadata": "source_id/published_at are null; no unverified publisher inference or date parsing",
        "raw_sha256": hashes, "configuration_sha256": checksum(config_path),
        "audit_input_sha256": config["required_input_sha256"],
        "code_sha256": {name: checksum(Path(__file__).resolve().parent / name)
                        for name in ["prepare_data.py", "audit_isot.py", "inspect_isot_quality.py"]},
        "git_revision": revision, "python": platform.python_version(),
        "counts": {"raw": len(records), "excluded": sum(r["status"] == "excluded" for r in ledger),
                   "duplicate_excess": sum(r["status"] == "duplicate" for r in ledger), "retained": len(split_rows),
                   "split_groups": len(groups), "multi_body_groups": sum(len(g["members"]) > 1 for g in groups)},
        "exclusions_by_reason": dict(Counter(r["reason"] for r in ledger if r["status"] == "excluded")),
        "output_sha256": {str(path.relative_to(root)).replace("\\", "/"): checksum(path) for path in output_files},
    }
    write_json(manifests / "metadata.json", metadata)


def verify(root, config_path, config, plan, rescan=False):
    records, ledger, groups, expected_rows, targets, near, eligible, hashes = plan
    processed, manifests = inside(root, config["processed_directory"]), inside(root, config["manifest_directory"])
    metadata = read_json(manifests / "metadata.json")
    require(metadata["configuration_sha256"] == checksum(config_path), "Output config changed")
    for relative, expected in metadata["output_sha256"].items():
        require(checksum(inside(root, relative)) == expected, f"Saved output checksum mismatch: {relative}")
    with (manifests / "split_manifest.csv").open(encoding="utf-8", newline="") as stream:
        saved_manifest = list(csv.DictReader(stream))
    require(saved_manifest == [{k: str(v) for k, v in row.items()} for row in expected_rows], "Saved split assignments differ")
    with (manifests / "preparation_manifest.csv").open(encoding="utf-8", newline="") as stream:
        require(list(csv.DictReader(stream)) == ledger, "Saved exclusions/provenance differ")
    expected = {r["record_id"]: r for r in expected_rows}
    seen_ids, body_splits, group_splits = set(), {}, {}
    actual_by_split = {}
    texts = {}
    for split in SPLITS:
        labels = Counter()
        with (processed / f"{split}.jsonl").open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                i = row["record_id"]
                require(i in expected and i not in seen_ids, "Unknown or repeated saved record ID")
                require(expected[i]["split"] == split, "Record in wrong saved split")
                require(row["text_original"] == records[i]["text"], "Saved article text changed")
                require(row["label_original"] == records[i]["label"] and
                        row["label_binary"] == expected[i]["label_binary"], "Saved label mismatch")
                require(row["input_type"] == "article" and row["dataset_version"] == config["dataset_version"], "Saved dataset metadata mismatch")
                require(row["duplicate_group_id"] == expected[i]["duplicate_group_id"], "Saved group mismatch")
                body = fingerprint(normalise(row["text_original"]))
                require(normalise(row["text_original"]) and body == expected[i]["body_sha256"], "Invalid saved body")
                require(body not in body_splits, "Repeated normalised body in saved outputs")
                body_splits[body] = split
                group = row["duplicate_group_id"]
                require(group_splits.get(group, split) == split, "Duplicate group crosses saved splits")
                group_splits[group] = split
                seen_ids.add(i)
                labels[row["label_original"]] += 1
                if rescan:
                    texts[body] = row["text_original"]
        actual_by_split[split] = dict(labels)
        require(all(labels[label] == targets[label][split] for label in targets), "Class target mismatch")
    require(seen_ids == set(expected), "Saved outputs omit eligible records")
    verified_edges = 0
    for pair in near["pairs"]:
        a, b = pair["a"], pair["b"]
        if a in eligible and b in eligible:
            require(body_splits[eligible[a]] == body_splits[eligible[b]], "Known near-duplicate pair crosses splits")
            verified_edges += 1
    rescanned = None
    if rescan:
        keys = sorted(texts)
        features = []
        for n, key in enumerate(keys, 1):
            features.append(hashed_shingles(texts[key]))
            if n % 5000 == 0:
                print(f"Verification: shingled {n}/{len(keys)} saved articles", flush=True)
        rescanned = 0
        for a, b, _ in similarity_pairs(features, progress=True):
            sa, sb = shingle_strings(texts[keys[a]]), shingle_strings(texts[keys[b]])
            if len(sa & sb) / len(sa | sb) >= .8 - 1e-10:
                require(body_splits[keys[a]] == body_splits[keys[b]], "Fresh near-duplicate scan found leakage")
                rescanned += 1
        require(rescanned == verified_edges, "Fresh near-duplicate scan differs from audit coverage")
    for filename, expected_hash in hashes.items():
        require(checksum(inside(root, config["raw_directory"]) / filename) == expected_hash, "Raw file changed")
    report = {
        "dataset_version": config["dataset_version"], "passed": True, "class_counts_by_split": actual_by_split,
        "retained_records_checked": len(seen_ids), "split_groups_checked": len(group_splits),
        "known_near_duplicate_pairs_checked": verified_edges, "fresh_near_duplicate_pairs_checked": rescanned,
        "duplicate_record_ids": 0, "repeated_normalised_bodies": 0, "cross_split_duplicate_groups": 0,
        "cross_split_known_near_pairs": 0, "cross_split_fresh_near_pairs": 0 if rescan else None,
        "raw_files_unchanged": True, "saved_output_checksums": metadata["output_sha256"],
        "scope": "Exact/normalised bodies and >=0.80 word-five-shingle Jaccard duplicates only; no guarantee for paraphrases, lower-overlap copies, sources or time periods.",
    }
    write_json(manifests / "verification.json", report)
    return report


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=root / "research/configs/isot_preparation.json")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--rescan-near-duplicates", action="store_true", help="Recheck all saved articles, not just cached audit edges")
    args = parser.parse_args()
    config = read_json(args.config)
    plan = make_plan(root, config)
    if not args.verify_only:
        prepare(root, args.config, config, plan)
    report = verify(root, args.config, config, plan, args.rescan_near_duplicates)
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
