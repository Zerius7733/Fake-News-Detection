"""Synthetic, hand-controlled feature-fidelity tests; production artifacts are never fitted."""

import json
import math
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
from calibrate import fit_sigmoid
from explain import FrozenTextExplainer, find_occurrences, nonoverlapping_highlights, pipeline_state


class ExplanationTests(unittest.TestCase):
    def fixtures(self):
        texts = np.asarray(["reliable measured report evidence", "official reliable report evidence",
                            "invented shocking rumor news", "false invented rumor news"] * 3, dtype=object)
        y = np.asarray([0, 0, 1, 1] * 3)
        base = Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
                         ("classifier", LogisticRegression(solver="liblinear"))]).fit(texts, y)
        # Deliberately known coefficients make the local arithmetic independent of training behaviour.
        classifier, vectorizer = base.named_steps["classifier"], base.named_steps["tfidf"]
        classifier.coef_[:] = 0
        for feature, value in {"reliable": -2., "report": -1., "invented": 3., "rumor": 2., "invented rumor": 4.}.items():
            classifier.coef_[0, vectorizer.vocabulary_[feature]] = value
        classifier.intercept_[:] = -.25
        calibrated = fit_sigmoid(base, texts, y)
        return base, calibrated

    def test_known_local_values_reconstruct_full_score_and_omit_honestly(self):
        base, calibrated = self.fixtures()
        engine = FrozenTextExplainer.from_models(base, calibrated)
        text = "reliable report invented rumor"
        result = engine.analyze(text, top_k=1)
        x = base.named_steps["tfidf"].transform([text])
        details = result["explanation"]["details"]
        self.assertAlmostEqual(details["raw_decision_score"], float(base.decision_function([text])[0]))
        self.assertAlmostEqual(details["intercept"] + details["all_feature_contribution_sum"], details["raw_decision_score"])
        self.assertAlmostEqual(details["displayed_feature_contribution_sum"] + details["omitted_feature_contribution_sum"],
                               details["all_feature_contribution_sum"])
        self.assertEqual(len(result["explanation"]["features"]), 2)
        for feature in result["explanation"]["features"]:
            index = base.named_steps["tfidf"].vocabulary_[feature["feature"]]
            self.assertAlmostEqual(feature["contribution"], float(x[0, index] * base.named_steps["classifier"].coef_[0, index]))
            self.assertEqual(feature["supports_class"], "fake" if feature["contribution"] > 0 else "real")
        expected = calibrated.predict_proba([text])[0]
        self.assertEqual(result["prediction"], ["real", "fake"][int(expected.argmax())])
        self.assertAlmostEqual(result["score"]["value"], float(expected.max()))
        self.assertEqual(result["recommendation"], "Further verification required")
        self.assertEqual(engine.analyze(text, top_k=50)["score"], result["score"])

    def test_repeated_phrases_unicode_offsets_and_overlap(self):
        base, calibrated = self.fixtures()
        text = "😀 INVENTED,\nRUMOR; invented rumor!"
        result = FrozenTextExplainer.from_models(base, calibrated).analyze(text)
        features = {f["feature"]: f for f in result["explanation"]["features"]}
        phrase = features["invented rumor"]
        self.assertEqual(phrase["occurrence_count"], 2)
        self.assertEqual(phrase["occurrences"][0]["start"], 2)  # Unicode code points, not UTF-16 units.
        for feature in features.values():
            for span in feature["occurrences"]:
                self.assertEqual(text[span["start"]:span["end"]], span["text"])
        highlights = result["explanation"]["highlights"]
        for left, right in zip(highlights, highlights[1:]):
            self.assertLessEqual(left["end"], right["start"])
        self.assertEqual(highlights, FrozenTextExplainer.from_models(base, calibrated).analyze(text)["explanation"]["highlights"])
        self.assertTrue(all(s["contribution_scope"] == "document_feature_total_not_per_occurrence" for s in highlights))

    def test_calibration_flip_does_not_relabel_feature_signs(self):
        base, calibrated = self.fixtures()
        # Controlled synthetic artifact: raw real score, final fake prediction from the sigmoid offset.
        classifier = base.named_steps["classifier"]
        classifier.coef_[:] = 0
        classifier.coef_[0, base.named_steps["tfidf"].vocabulary_["reliable"]] = -.1
        classifier.intercept_[:] = -.1
        sigmoid = calibrated.calibrated_classifiers_[0].calibrators[0]
        sigmoid.a_, sigmoid.b_ = -1., -1.
        result = FrozenTextExplainer.from_models(base, calibrated).analyze("reliable")
        self.assertEqual(result["prediction"], "fake")
        self.assertEqual(result["explanation"]["details"]["raw_prediction"], "real")
        feature = result["explanation"]["features"][0]
        self.assertEqual(feature["supports_class"], "real")
        self.assertEqual(feature["relation_to_prediction"], "opposes")
        self.assertTrue(result["explanation"]["details"]["calibration_changed_prediction"])

    def test_no_features_invalid_input_and_experimental_claims(self):
        base, calibrated = self.fixtures()
        engine = FrozenTextExplainer.from_models(base, calibrated)
        result = engine.analyze("zzxyunseenwordqq")
        self.assertEqual(result["explanation"]["status"], "no_matching_features")
        self.assertEqual(result["explanation"]["features"], [])
        self.assertAlmostEqual(result["explanation"]["details"]["raw_decision_score"], -.25)
        claim = engine.analyze("reliable report", input_type="claim")
        self.assertEqual(claim["evaluation_status"], "experimental")
        self.assertEqual(claim["score"]["type"], "uncalibrated_probability")
        for text in [None, "", " \n\t "]:
            with self.assertRaises(ValueError):
                engine.analyze(text)
        with self.assertRaises(ValueError):
            engine.analyze("text", top_k=True)
        with self.assertRaises(ValueError):
            engine.analyze("text", input_type="url")

    def test_unicode_preprocessing_fails_closed_and_raw_markup_is_not_executed(self):
        base, calibrated = self.fixtures()
        engine = FrozenTextExplainer.from_models(base, calibrated)
        result = engine.analyze("İstanbul reliable report")
        self.assertTrue(result["explanation"]["offset_mapping"].startswith("unavailable"))
        self.assertEqual(result["explanation"]["highlights"], [])
        self.assertTrue(result["explanation"]["features"])
        markup = "<script>invented rumor</script>"
        result = engine.analyze(markup)
        self.assertTrue(result["explanation"]["features"])
        self.assertTrue(math.isfinite(result["score"]["value"]))
        json.dumps(result, allow_nan=False)

    def test_zero_weight_matches_are_not_called_out_of_vocabulary(self):
        base, calibrated = self.fixtures()
        base.named_steps["classifier"].coef_[:] = 0
        result = FrozenTextExplainer.from_models(base, calibrated).analyze("reliable report")
        self.assertEqual(result["explanation"]["status"], "no_nonzero_contributions")
        self.assertGreater(result["explanation"]["details"]["active_feature_count"], 0)
        self.assertEqual(result["explanation"]["features"], [])

    def test_explanation_never_refits_or_mutates_learned_parameters(self):
        base, calibrated = self.fixtures()
        engine = FrozenTextExplainer.from_models(base, calibrated)
        before = pipeline_state(base)
        with patch.object(base, "fit", side_effect=AssertionError("No fitting")), \
             patch.object(calibrated, "fit", side_effect=AssertionError("No fitting")), \
             patch.object(base.named_steps["tfidf"], "fit", side_effect=AssertionError("No fitting")):
            engine.analyze("invented rumor and reliable report")
        self.assertEqual(before, pipeline_state(base))
        base.named_steps["classifier"].coef_[0, 0] += 1
        with self.assertRaisesRegex(ValueError, "state changed"):
            engine.analyze("invented rumor")

    def test_corpus_files_blocked_and_library_importable(self):
        repo = Path(__file__).resolve().parents[3]
        scratch = repo / "tmp"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="isot-explain-test-", dir=scratch) as directory:
            self.assertTrue(Path(directory).resolve().is_relative_to(scratch.resolve()))
            code = ("import sys; from pathlib import Path; from research.explain import install_dataset_guard; "
                    "root=Path(sys.argv[1]); install_dataset_guard(root); open(root/'data/processed/test.jsonl','rb')")
            proc = subprocess.run([sys.executable, "-c", code, directory], cwd=repo, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("PermissionError", proc.stderr)


if __name__ == "__main__":
    unittest.main()
