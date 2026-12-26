"""Tiny offline fixtures for training-only vocabulary, metrics and holdout isolation."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from audit_isot import checksum
from train_baseline import metrics, read_split, train_candidates, validation_output


class BaselineTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / "tmp"
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="isot-baseline-test-", dir=scratch)
        self.root = Path(self.temp.name).resolve()
        self.assertTrue(self.root.is_relative_to(scratch.resolve()))

    def tearDown(self):
        self.temp.cleanup()

    def test_metrics_against_hand_calculated_confusion_matrix(self):
        y = np.array([0, 0, 1, 1])
        pred = np.array([0, 1, 1, 1])
        probabilities = np.array([[.8, .2], [.4, .6], [.2, .8], [.1, .9]])
        result = metrics(y, pred, probabilities)
        self.assertEqual(result["confusion_matrix"], [[1, 1], [0, 2]])
        self.assertEqual(result["accuracy"], .75)
        self.assertAlmostEqual(result["macro_f1"], ((2 / 3) + .8) / 2)
        self.assertAlmostEqual(result["per_class"]["fake"]["precision"], 2 / 3)
        self.assertAlmostEqual(result["uncalibrated_brier_fake"], (.04 + .36 + .04 + .01) / 4)
        with self.assertRaisesRegex(ValueError, "Invalid probabilities"):
            metrics(y, pred, np.full((4, 2), np.nan))

    def test_validation_only_tokens_never_enter_vocabulary_and_models_reload(self):
        train = {"texts": ["reliable measured report", "reliable verified report", "false sensational rumor", "false invented rumor"],
                 "y": np.array([0, 0, 1, 1])}
        validation = {"texts": ["reliable report validationonlytoken", "false rumor validationonlytoken"], "y": np.array([0, 1])}
        config = {"seed": 42, "ngram_ranges": [[1, 1]], "C_values": [1.0, 10.0], "class_weights": [None],
                  "vectorizer": {"min_df": 1}, "classifier": {"solver": "liblinear", "max_iter": 1000}}
        majority, dummy_metrics, model, best, trials, _ = train_candidates(train, validation, config)
        self.assertNotIn("validationonlytoken", model.named_steps["tfidf"].vocabulary_)
        self.assertEqual(len(trials), 2)
        self.assertEqual(best["C"], 1.0)
        self.assertTrue(all(t["converged"] for t in trials))
        for name, fitted in [("dummy", majority), ("lr", model)]:
            path = self.root / f"{name}.joblib"
            joblib.dump(fitted, path)
            loaded = joblib.load(path)
            a, p, _ = validation_output(fitted, validation)
            b, q, _ = validation_output(loaded, validation)
            np.testing.assert_array_equal(a, b)
            np.testing.assert_allclose(p, q, rtol=0, atol=1e-12)

    def test_loader_rejects_holdouts_and_changed_snapshots(self):
        config = {"processed_directory": "data/processed/fixture", "dataset_version": "fixture"}
        for split in ["test", "calibration"]:
            with self.assertRaisesRegex(ValueError, "Only train and validation"):
                read_split(self.root, config, {}, split)
        path = self.root / config["processed_directory"] / "train.jsonl"
        path.parent.mkdir(parents=True)
        rows = [{"record_id": f"r{i}", "dataset_version": "fixture", "input_type": "article",
                 "label_binary": i, "label_original": ["real", "fake"][i],
                 "text_original": ["reliable body", "misleading body"][i], "duplicate_group_id": f"g{i}"} for i in range(2)]
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        metadata = {"output_sha256": {"data/processed/fixture/train.jsonl": checksum(path)},
                    "class_targets": {"real": {"train": 1}, "fake": {"train": 1}}}
        self.assertEqual(len(read_split(self.root, config, metadata, "train")["texts"]), 2)
        path.write_text(path.read_text() + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Changed train snapshot"):
            read_split(self.root, config, metadata, "train")

    def test_audit_guard_blocks_file_access_before_open(self):
        research = str(Path(__file__).resolve().parents[2])
        code = ("import sys; from pathlib import Path; "
                "sys.path.insert(0, sys.argv[1]); "
                "from train_baseline import install_holdout_guard; "
                "install_holdout_guard(Path(sys.argv[2])); "
                "open(Path(sys.argv[2]) / sys.argv[3], 'rb')")
        for filename in ["test.jsonl", "calibration.jsonl"]:
            result = subprocess.run([sys.executable, "-c", code, research, str(self.root), filename],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("PermissionError", result.stderr)
            self.assertNotIn("FileNotFoundError", result.stderr)


if __name__ == "__main__":
    unittest.main()
