# Anukom release-clean — model card

**Status:** training recipe, license-clean data and Kaggle kernel are ready;
adapter weights are pending the next GPU run (Kaggle quota returns 2026-12-26;
Vast credit is currently $0). Do not treat this card as a benchmark report
until the adapter is trained and evaluated.

## Model details

- **Base model:** `google/mt5-base` (Apache-2.0)
- **Adapter:** LoRA, rank 32, alpha 64, dropout 0.05, target modules
  `q,k,v,o,wi_0,wi_1,wo` (13.57M trainable parameters, 2.28%)
- **Task:** English / Chinese / Japanese / Korean → Bengali translation
- **Prompt:** `translate {English|Chinese|Japanese|Korean} to Bengali: <source>`
- **Training data:** `data/sft_release_clean_v1.jsonl` (151,057 rows),
  validation `data/sft_release_clean_v1.dev.jsonl` (3,083 rows)
- **Data licenses:** Anuvaad CC-BY-4.0, ALT CC-BY-4.0, WikiMatrix
  CC-BY-SA-4.0. See `ATTRIBUTION.md`.

### Language distribution

| Source language | Train rows | Dev rows |
|---|---:|---:|
| English | 107,792 | 2,200 |
| Japanese | 20,458 | 418 |
| Chinese | 18,147 | 370 |
| Korean | 4,660 | 95 |

## Intended use

- Research and product prototyping for Bengali translation.
- Batch translation of news/Wikipedia-style sentences.
- Comparing a fully permissive release track against the research baselines.

## Out-of-scope use

- Legal, medical, financial or safety-critical translation without human
  review.
- Long documents without sentence segmentation.
- Language pairs other than en/zh/ja/ko → bn.
- Claims of parity with NLLB-200 or commercial translation systems.

## Training recipe

```bash
python scripts/train_release_clean.py \
  --data data/sft_release_clean_v1.jsonl \
  --dev-data data/sft_release_clean_v1.dev.jsonl \
  --model-dir models/mt5-base \
  --output-dir output/anukom-release-clean \
  --precision bf16 \
  --max-steps 6000 \
  --lang-weights en=0.5,ja=0.2,zh=0.2,ko=0.1
```

Defaults: effective batch 32 (8 × 4), lr 2e-5, cosine schedule, warmup 150,
max gradient norm 1.0, max sequence length 256. The adapter is initialized
from the base model, **not** from the 500k research adapter.

### Kaggle kernel

- Dataset: `joysriramsarkar/anukom-data-release-clean` (includes the prebuilt
  `sft_release_clean_v1.jsonl` and `sft_release_clean_v1.dev.jsonl` split).
- Kernel: `kaggle/kernel-release-clean/`
  (`joysriramsarkar/anukom-train-release-clean`, private, T4 GPU, fp32).
- Guards: loads only the prebuilt audited split; hard-fails on any row whose
  `license` is not `CC-BY-4.0`/`CC-BY-SA-4.0` or that contains decomposed
  Bengali nukta; never searches input datasets for research checkpoints.
- Push when Kaggle GPU quota is available:
  `.venv/bin/kaggle kernels push -p kaggle/kernel-release-clean`

## Evaluation

Pending. Evaluate on the same 800-sentence FLORES+ subset used for the research
runs, with NFC-normalized Bengali output, and report chrF++, BLEU and COMET.
Do not compare against the research 500k model without stating the different
training-data licenses and sizes.

## Limitations

- mT5-base is not a translation-specialist model; rare named entities,
  numbers and place names may be wrong.
- The clean mix is smaller and more English-heavy than the research 500k mix.
- WikiMatrix/Anuvaad domains differ from FLORES+ Wikipedia/news text.
- No human evaluation has been performed for this adapter yet.

## License

- Original code, scripts and LoRA adapter delta: **CC0-1.0** (`LICENSE`).
- Base mT5 and combined model weights: **Apache-2.0** (`LICENSE-MODEL`).
- Training data: upstream licenses; derived data **CC-BY-SA-4.0**
  (`ATTRIBUTION.md`).
- The 500k research adapter and NLLB-600M engine are **research-only** and are
  not part of this release.

This is an engineering license audit, not legal advice. If a downstream use
requires a single license for the combined model, use Apache-2.0 and retain
the mT5 NOTICE; if it requires share-alike for the data, comply with
CC-BY-SA-4.0 for the data and derivatives.
