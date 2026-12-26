"""Preparation checks use only synthetic local data; no downloaded datasets required."""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from audit_isot import checksum, fingerprint, normalise
from prepare_data import allocate_groups, integer_targets, make_plan, prepare, verify


def dump(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


class AllocationTests(unittest.TestCase):
    def test_rounding_and_invalid_sizes(self):
        self.assertEqual(integer_targets(30, dict(train=70, validation=10, calibration=10, test=10)),
                         dict(train=21, validation=3, calibration=3, test=3))
        self.assertEqual(sum(integer_targets(17086, dict(train=70, validation=10, calibration=10, test=10)).values()), 17086)
        with self.assertRaises(ValueError):
            integer_targets(3, dict(train=70, validation=10, calibration=10, test=10))
        with self.assertRaises(ValueError):
            integer_targets(30, dict(train=70, validation=10, calibration=10, test=9))

    def test_group_assignment_is_order_independent_and_seeded(self):
        groups = [{"id": str(i), "label": "fake", "members": [i]} for i in range(100)]
        groups[0]["members"] = [100, 101, 102]
        ratios = dict(train=70, validation=10, calibration=10, test=10)
        first, targets = allocate_groups(groups, ratios, 42)
        reversed_order, _ = allocate_groups(list(reversed(groups)), ratios, 42)
        other_seed, _ = allocate_groups(groups, ratios, 43)
        self.assertEqual(first, reversed_order)
        self.assertNotEqual(first, other_seed)
        self.assertEqual(len(first), len(groups))
        for split, target in targets["fake"].items():
            self.assertEqual(sum(len(g["members"]) for g in groups if first[g["id"]] == split), target)

    def test_unsplittable_group_fails_instead_of_leaking(self):
        with self.assertRaisesRegex(ValueError, "Cannot fit"):
            allocate_groups([{"id": "large", "label": "fake", "members": list(range(100))}],
                            dict(train=70, validation=10, calibration=10, test=10), 42)


class PreparationTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / "tmp"
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="isot-prep-test-", dir=scratch)
        self.root = Path(self.temp.name).resolve()
        self.assertTrue(self.root.is_relative_to(scratch.resolve()))
        raw = self.root / "data/raw/isot"
        raw.mkdir(parents=True)
        self.rows = {}
        for filename, label in [("Fake.csv", "fake"), ("True.csv", "real")]:
            rows = [{"title": f"Title {i}", "text": " ".join(f"{label}_{i}_{j}" for j in range(50)),
                     "subject": "metadata", "date": "not parsed"} for i in range(30)]
            if label == "fake":
                rows[1]["text"] = rows[0]["text"] + " updated additional details"
                rows += [dict(rows[2]), {**rows[0], "text": " \t "},
                         {**rows[0], "text": "Watch now"}, {**rows[0], "text": "Listen to our show"}]
            with (raw / filename).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=["title", "text", "subject", "date"])
                writer.writeheader()
                writer.writerows(rows)
            self.rows[filename] = rows
        hashes = {name: checksum(raw / name) for name in self.rows}
        docs, by_body = [], {}
        for filename, label in [("Fake.csv", "fake"), ("True.csv", "real")]:
            for n, row in enumerate(self.rows[filename], 1):
                body = normalise(row["text"])
                if not body:
                    continue
                key = fingerprint(body)
                member = {"id": f"isot:{filename}:{n}", "label": label}
                if key not in by_body:
                    by_body[key] = len(docs)
                    docs.append({"index": len(docs), "body_sha256": key, "records": []})
                docs[by_body[key]]["records"].append(member)
        near = {"documents": docs, "pairs": [{"a": 0, "b": 1, "jaccard": .9}]}
        policy = {"exclude_blank_bodies": True, "snapshot": hashes,
                  "quarantine_short_records_manifest": "audit/short.json",
                  "reviewed_record_quarantine": [{"id": "isot:Fake.csv:34", "reason": "broadcast_promotion_without_news_article_body"}],
                  "near_duplicates": {"word_shingle_size": 5, "jaccard_threshold": .8, "manifest": "audit/near.json"}}
        inputs = {"audit/policy.json": policy, "audit/near.json": near,
                  "audit/short.json": [{"records": [{"id": "isot:Fake.csv:33"}]}],
                  "audit/summary.json": {"input_files": {name: {"sha256": sha} for name, sha in hashes.items()}}}
        for name, payload in inputs.items():
            dump(self.root / name, payload)
        self.config = {"dataset_id": "isot", "dataset_version": "fixture", "seed": 42,
                       "split_percentages": dict(train=70, validation=10, calibration=10, test=10),
                       "label_mapping": {"real": 0, "fake": 1}, "raw_directory": "data/raw/isot",
                       "processed_directory": "data/processed/fixture", "manifest_directory": "artifacts/fixture",
                       "quality_policy": "audit/policy.json", "quality_summary": "audit/summary.json",
                       "required_input_sha256": {name: checksum(self.root / name) for name in inputs},
                       "expected_retained_by_class": {"fake": 30, "real": 30}, "protocol": "synthetic test"}
        self.config_path = self.root / "config.json"
        dump(self.config_path, self.config)

    def tearDown(self):
        self.temp.cleanup()

    def test_prepare_verify_provenance_and_byte_reproducibility(self):
        plan = make_plan(self.root, self.config)
        prepare(self.root, self.config_path, self.config, plan)
        report = verify(self.root, self.config_path, self.config, plan)
        self.assertEqual(report["retained_records_checked"], 60)
        self.assertEqual(report["known_near_duplicate_pairs_checked"], 1)
        ledger = {r["record_id"]: r for r in plan[1]}
        self.assertEqual(ledger["isot:Fake.csv:31"]["status"], "duplicate")
        self.assertEqual(ledger["isot:Fake.csv:31"]["representative_id"], "isot:Fake.csv:3")
        self.assertEqual(ledger["isot:Fake.csv:32"]["reason"], "blank_body")
        self.assertEqual(ledger["isot:Fake.csv:33"]["reason"], "reviewed_short_non_article_body")
        assignments = {r["record_id"]: r for r in plan[3]}
        self.assertEqual(assignments["isot:Fake.csv:1"]["split"], assignments["isot:Fake.csv:2"]["split"])
        first = report["saved_output_checksums"]
        prepare(self.root, self.config_path, self.config, make_plan(self.root, self.config))
        self.assertEqual(first, verify(self.root, self.config_path, self.config, plan)["saved_output_checksums"])

    def test_changed_raw_and_stale_audit_are_rejected(self):
        raw = self.root / "data/raw/isot/True.csv"
        original = raw.read_bytes()
        raw.write_bytes(original + b"\n")
        with self.assertRaisesRegex(ValueError, "checksum differs"):
            make_plan(self.root, self.config)
        raw.write_bytes(original)
        dump(self.root / "audit/near.json", {"documents": [], "pairs": []})
        with self.assertRaisesRegex(ValueError, "changed audit"):
            make_plan(self.root, self.config)

    def test_unknown_quarantine_and_cross_label_group_are_rejected(self):
        policy_path = self.root / "audit/policy.json"
        policy = json.loads(policy_path.read_text())
        policy["reviewed_record_quarantine"].append({"id": "isot:Fake.csv:999", "reason": "invalid"})
        dump(policy_path, policy)
        self.config["required_input_sha256"]["audit/policy.json"] = checksum(policy_path)
        with self.assertRaisesRegex(ValueError, "unknown records"):
            make_plan(self.root, self.config)
        policy["reviewed_record_quarantine"].pop()
        dump(policy_path, policy)
        self.config["required_input_sha256"]["audit/policy.json"] = checksum(policy_path)
        near_path = self.root / "audit/near.json"
        near = json.loads(near_path.read_text())
        real_index = next(d["index"] for d in near["documents"] if d["records"][0]["label"] == "real")
        near["pairs"].append({"a": 0, "b": real_index, "jaccard": .95})
        dump(near_path, near)
        self.config["required_input_sha256"]["audit/near.json"] = checksum(near_path)
        with self.assertRaisesRegex(ValueError, "group label conflict"):
            make_plan(self.root, self.config)

    def test_modified_output_is_rejected(self):
        plan = make_plan(self.root, self.config)
        prepare(self.root, self.config_path, self.config, plan)
        output = self.root / "data/processed/fixture/test.jsonl"
        output.write_text(output.read_text() + "{}\n")
        with self.assertRaisesRegex(ValueError, "output checksum mismatch"):
            verify(self.root, self.config_path, self.config, plan)


if __name__ == "__main__":
    unittest.main()
