"""Offline checks for the lexical duplicate join and descriptive review helpers."""

import itertools
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from inspect_isot_quality import components, shingle_strings, short_category, similarity_pairs


class QualityAuditTests(unittest.TestCase):
    def test_prefix_join_matches_brute_force(self):
        rng = random.Random(42)
        sets = [{1, 2, 3, 4}, {1, 2, 3, 4, 5}, {1, 2, 3, 4}, set(), {90}]
        for _ in range(80):
            features = set(range(rng.randint(5, 35)))
            features.update(rng.sample(range(40, 100), rng.randint(0, 8)))
            sets.append(features)
        for threshold in [0.8, 0.9, 0.95, 1.0]:
            expected = {}
            for a, b in itertools.combinations(range(len(sets)), 2):
                if not sets[a] or not sets[b]:
                    continue
                score = len(sets[a] & sets[b]) / len(sets[a] | sets[b])
                if score >= threshold - 1e-10:
                    expected[(a, b)] = score
            actual = {tuple(sorted((a, b))): score for a, b, score in similarity_pairs(sets, threshold)}
            self.assertEqual(actual, expected, threshold)

    def test_shingles_preserve_words_but_ignore_punctuation_and_case(self):
        self.assertEqual(shingle_strings("Ａ, b c D e!"), shingle_strings("a b c d e"))
        self.assertNotEqual(shingle_strings("watch"), shingle_strings("enjoy"))
        self.assertEqual(shingle_strings("!"), set())
        self.assertNotEqual(shingle_strings("a b c d e f"), shingle_strings("f e d c b a"))

    def test_chain_stays_in_one_component_without_singletons(self):
        self.assertEqual(components(4, [(0, 1), (1, 2)]), [[0, 1, 2]])

    def test_categories_describe_content_without_assigning_truth(self):
        rows = [{"id": "isot:Fake.csv:1"}]
        self.assertEqual(short_category("https://example.com", rows), "url_only")
        self.assertEqual(short_category("Watch the video below", rows), "media_or_external_content_teaser")
        self.assertEqual(short_category("Via: Example", rows), "source_or_read_more_only")
        self.assertEqual(short_category("document.createElement('script')", rows), "embedded_script")


if __name__ == "__main__":
    unittest.main()
