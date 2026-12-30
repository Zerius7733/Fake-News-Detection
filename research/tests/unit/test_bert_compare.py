"""Checks for whole-article token coverage in the optional BERT experiment."""

import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("torch", "transformers")),
                     "Optional BERT research dependencies are unavailable")
class BertEmbeddingTests(unittest.TestCase):
    def test_long_articles_weight_each_token_once_and_ignore_padding(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        try:
            import torch
            from bert_compare import embed
        finally:
            sys.path.pop(0)

        class Tokenizer:
            cls_token_id, sep_token_id = 101, 102

            def __call__(self, texts, **kwargs):
                return {"input_ids": [list(map(int, text.split())) for text in texts]}

            def pad(self, encoding, return_tensors):
                sequences = encoding["input_ids"]
                width = max(map(len, sequences))
                return {"input_ids": torch.tensor([s + [0] * (width - len(s)) for s in sequences])}

        class Encoder:
            config = SimpleNamespace(hidden_size=1)

            def __call__(self, input_ids):
                return SimpleNamespace(last_hidden_state=input_ids.unsqueeze(-1).float())

        embeddings, counts = embed(
            ["1 2 3 4 20", "24 25", "31"], Tokenizer(), Encoder(),
            torch.device("cpu"), chunk_size=5, batch_size=2,
        )
        np.testing.assert_array_equal(counts, [5, 2, 1])
        np.testing.assert_allclose(embeddings[:, 0], [6, 24.5, 31])
