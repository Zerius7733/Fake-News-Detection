# Offline BERT Mini comparison

`isot-bert-mini-v1` compares the frozen TF-IDF baseline with a contextual classifier. It uses Google's four-layer, 256-hidden-unit [BERT Mini encoder](https://huggingface.co/google/bert_uncased_L-4_H-256_A-4/tree/387825ce42dbb39b87911cdf8e383ee3b25184f8) (Apache-2.0). BERT's pretrained weights stay frozen. A logistic regression head is fitted to BERT article embeddings. This keeps the comparison feasible on local hardware and tests contextual features with the same classifier family as the baseline.

From the repository root, with the frozen ISOT train, calibration and validation files prepared:

```powershell
python -m pip install -r research/requirements-bert.txt
python research/bert_compare.py train
python research/bert_compare.py compare path/to/article.txt
```

Training downloads or reuses the pinned, checksum-verified checkpoint under `tmp/bert-mini-checkpoint/`. The CLI uses CUDA when available. To choose a device explicitly, pass `--device cpu` or `--device cuda` before the subcommand. The comparison reads a UTF-8 article file and prints both predictions and class probabilities without printing or storing the article body. It loads and verifies the saved local BERT artifact and frozen TF-IDF model.

## Protocol

- Tokenize the article into WordPieces and partition it into consecutive chunks of up to 256 positions including special tokens. Mean-pool the final contextual embeddings across all content tokens, excluding padding and special tokens. Words in the same chunk provide context for each other. Context does not cross chunk boundaries. Every emitted content token contributes once.
- Fit the logistic regression head on `train` and fit a sigmoid on the dedicated `calibration` split with the head frozen. The fixed configuration reports pre- and post-calibration metrics on `validation`. The training process blocks access to the historical ISOT test.
- Save checkpoint and split provenance, run configuration, runtime versions and hardware in `artifacts/models/isot-bert-mini-v1/manifest.json`. Git ignores the model weights and tokenizer in the run's `local/` subfolder. The validation report under `reports/metrics/isot-bert-mini-v1/validation.json` records scores, reliability bins, runtime and long-article coverage.

The CLI output is an experimental article comparison. The API and web app serve the frozen TF-IDF model. An external comparison requires a new labelled article set with audited overlap and publisher provenance. The ISOT validation results provide no coverage for unfamiliar publishers or short claims. Claim verification requires supporting or refuting evidence from sources.

## Recorded development run

The first run took about 149 seconds on an NVIDIA GeForce RTX 2050. On the 3,828 ISOT validation articles, the sigmoid model had 98.56% accuracy, 0.9855 macro F1 and a Brier score of 0.01179. Of those articles, 2,929 required more than one BERT chunk. The saved report includes both calibrated and uncalibrated results. [Validation report](../reports/metrics/isot-bert-mini-v1/validation.json)
