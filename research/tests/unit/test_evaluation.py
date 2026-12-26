"""Synthetic checks for frozen evaluation, hash-checked loading and dataset isolation."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from calibrate import fit_sigmoid
from evaluate import evaluate_model, forbid_fitting, frozen_state, test_data as load_test_data


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / "tmp"
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="isot-eval-test-", dir=scratch)
        self.root = Path(self.temp.name).resolve()
        self.assertTrue(self.root.is_relative_to(scratch.resolve()))

    def tearDown(self):
        self.temp.cleanup()

    def fixtures(self):
        texts = np.asarray(["reliable measured report", "official reliable report", "invented false rumor", "sensational false rumor"], dtype=object)
        y = np.array([0, 0, 1, 1])
        base = Pipeline([("tfidf", TfidfVectorizer()), ("classifier", LogisticRegression(solver="liblinear"))]).fit(texts, y)
        dummy = DummyClassifier(strategy="most_frequent").fit(texts, y)
        calibrated = fit_sigmoid(base, np.tile(texts, 3), np.tile(y, 3))
        return texts, y, base, dummy, calibrated

    def test_three_models_predict_without_mutation_or_fitting(self):
        texts, y, base, dummy, calibrated = self.fixtures()
        for model in [base, dummy, calibrated]:
            before = frozen_state(model)
            result, predictions, probabilities = evaluate_model(model, texts, y)
            self.assertTrue(result["model_state_unchanged"])
            self.assertEqual(before, frozen_state(model))
            np.testing.assert_array_equal(predictions, probabilities.argmax(axis=1))
            self.assertEqual(sum(map(sum, result["confusion_matrix_real_fake"])), len(y))

    def test_loaded_identity_cache_is_ignored_but_changed_weights_are_detected(self):
        texts, y, base, _, _ = self.fixtures()
        base.named_steps["tfidf"]._stop_words_id = -1  # Simulate another process's cached identity.
        path = self.root / "base.joblib"
        joblib.dump(base, path)
        loaded = joblib.load(path)
        before = frozen_state(loaded)
        evaluate_model(loaded, texts, y)
        self.assertEqual(before, frozen_state(loaded))
        loaded.named_steps["classifier"].coef_[0, 0] += 1
        self.assertNotEqual(before, frozen_state(loaded))

    def test_fit_and_nested_transform_fitting_are_blocked_and_restored(self):
        texts, y, base, _, _ = self.fixtures()
        before = joblib.hash(base)
        with forbid_fitting(base):
            with self.assertRaisesRegex(RuntimeError, "Fitting forbidden"):
                base.fit(texts, y)
            with self.assertRaisesRegex(RuntimeError, "Fitting forbidden"):
                base.named_steps["tfidf"].fit_transform(texts)
            with self.assertRaisesRegex(RuntimeError, "Fitting forbidden"):
                base.named_steps["classifier"].fit(np.ones((4, 1)), y)
        self.assertEqual(before, joblib.hash(base))

    def test_test_loader_checks_snapshot_and_labels(self):
        path = self.root / "data/processed/fixture/test.jsonl"
        path.parent.mkdir(parents=True)
        rows = [{"record_id": f"r{i}", "dataset_version": "fixture", "input_type": "article", "label_binary": i,
                 "label_original": ["real", "fake"][i], "text_original": ["reliable report", "invented rumor"][i],
                 "duplicate_group_id": f"g{i}"} for i in range(2)]
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        config = {"processed_directory": "data/processed/fixture", "dataset_version": "fixture", "expected_test_sha256": sha}
        metadata = {"output_sha256": {"data/processed/fixture/test.jsonl": sha}, "class_targets": {"real": {"test": 1}, "fake": {"test": 1}}}
        loaded, texts, y, groups, actual_sha = load_test_data(self.root, config, metadata)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(groups, 2)
        self.assertEqual(actual_sha, sha)
        path.write_text(path.read_text() + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Changed test snapshot"):
            load_test_data(self.root, config, metadata)

    def test_non_test_dataset_reads_are_blocked(self):
        code = ("import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); "
                "from evaluate import install_test_only_guard; install_test_only_guard(Path(sys.argv[2])); "
                "open(Path(sys.argv[2])/sys.argv[3],'rb')")
        for name in ["train.jsonl", "validation.jsonl", "calibration.jsonl"]:
            result = subprocess.run([sys.executable, "-c", code, str(Path(__file__).resolve().parents[2]), str(self.root), name],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("PermissionError", result.stderr)


if __name__ == "__main__":
    unittest.main()
