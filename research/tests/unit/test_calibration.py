"""Synthetic checks for probability metrics, grouped cross-fitting and frozen fitting."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from calibrate import cross_fitted_probabilities, fit_sigmoid, fitted_state, probability_metrics, reliability_bins


class CalibrationTests(unittest.TestCase):
    def model(self):
        return Pipeline([("tfidf", TfidfVectorizer()), ("classifier", LogisticRegression(solver="liblinear"))]).fit(
            ["measured reliable report", "reliable official report", "invented sensational rumor", "false invented rumor"], [0, 0, 1, 1])

    def data(self):
        texts = np.asarray(["reliable report" if i % 2 == 0 else "invented rumor" for i in range(60)], dtype=object)
        y = np.arange(60) % 2
        # Pairs have the same label and stay together in every fold.
        groups = np.asarray([f"{i % 2}:{i // 4}" for i in range(60)])
        return texts, y, groups

    def test_reliability_boundaries_and_empty_bins(self):
        bins, ece = reliability_bins(np.asarray([0, 1, 1]), np.asarray([0., .5, 1.]))
        self.assertEqual([b["count"] for b in bins], [1, 0, 0, 0, 0, 1, 0, 0, 0, 1])
        self.assertIsNone(bins[1]["mean_probability"])
        self.assertAlmostEqual(ece, 1 / 6)
        with self.assertRaisesRegex(ValueError, "Invalid probabilities"):
            reliability_bins([1], [float("nan")])

    def test_confidence_and_brier_against_hand_calculation(self):
        result = probability_metrics(np.array([0, 0, 1, 1]), np.array([[.8, .2], [.4, .6], [.2, .8], [.1, .9]]))
        self.assertAlmostEqual(result["brier_fake"], .1125)
        self.assertAlmostEqual(result["mean_predicted_confidence"], .775)
        self.assertAlmostEqual(result["mean_confidence_incorrect"], .6)
        self.assertEqual(result["errors"], 1)
        self.assertEqual(result["confusion_matrix_real_fake"], [[1, 1], [0, 2]])
        with self.assertRaisesRegex(ValueError, "Invalid probability distribution"):
            probability_metrics(np.array([0, 1]), np.array([[.2, .2], [.8, .8]]))

    def test_sigmoid_never_refits_base_or_vectorizer(self):
        base = self.model()
        texts, y, _ = self.data()
        state = fitted_state(base)
        with patch.object(base, "fit", side_effect=AssertionError("Base must remain frozen")):
            calibrated = fit_sigmoid(base, texts, y)
        self.assertEqual(state, fitted_state(base))
        self.assertEqual(calibrated.classes_.tolist(), [0, 1])
        probabilities = calibrated.predict_proba(texts)
        self.assertTrue(np.isfinite(probabilities).all())
        self.assertTrue(np.allclose(probabilities.sum(axis=1), 1))

    def test_grouped_oof_coverage_is_reproducible_and_base_unchanged(self):
        base = self.model()
        texts, y, groups = self.data()
        state = fitted_state(base)
        first, folds, details = cross_fitted_probabilities(base, texts, y, groups)
        second, folds2, _ = cross_fitted_probabilities(base, texts, y, groups)
        np.testing.assert_allclose(first, second, rtol=0, atol=1e-12)
        np.testing.assert_array_equal(folds, folds2)
        self.assertEqual(sum(d["heldout_records"] for d in details), len(y))
        for group in set(groups):
            self.assertEqual(len(set(folds[groups == group])), 1)
        self.assertEqual(fitted_state(base), state)

    def test_test_file_access_is_blocked(self):
        scratch = Path(__file__).resolve().parents[3] / "tmp"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="isot-calibration-test-", dir=scratch) as directory:
            self.assertTrue(Path(directory).resolve().is_relative_to(scratch.resolve()))
            code = ("import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); "
                    "from calibrate import install_calibration_guard; "
                    "install_calibration_guard(Path(sys.argv[2])); "
                    "open(Path(sys.argv[2])/sys.argv[3],'rb')")
            for name in ["test.jsonl", "train.jsonl", "validation.jsonl"]:
                result = subprocess.run([sys.executable, "-c", code, str(Path(__file__).resolve().parents[2]), directory, name],
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("PermissionError", result.stderr)


if __name__ == "__main__":
    unittest.main()
