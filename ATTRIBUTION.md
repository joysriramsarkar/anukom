# Attribution and upstream licenses

Anukom's release-track adapter is trained only on the audited
`kaggle/data-release-clean/train_release_clean_mix.jsonl` mixture. The table
below records every upstream source, its license and the modifications made
for this project.

## Training data (release track)

| Source | Rows in clean mix | License | Upstream |
|---|---:|---|---|
| Anuvaad | 75,152 train + 1,544 dev | CC-BY-4.0 | https://opus.nlpl.eu/Anuvaad.php |
| ALT | 24,718 train + 507 dev | CC-BY-4.0 | https://opus.nlpl.eu/ALT.php |
| WikiMatrix | 51,187 train + 1,032 dev | CC-BY-SA-4.0 | https://opus.nlpl.eu/WikiMatrix.php |

Modifications: exact-deduplication, NFC normalization, Bengali nukta
recomposition, removal of too-short/non-Bengali rows, removal of ambiguous
source-target pairs, and exact-source decontamination against FLORES+ and
IN22 evaluation sets. The derived SFT files are:

- `data/sft_release_clean_v1.jsonl` (151,057 train rows)
- `data/sft_release_clean_v1.dev.jsonl` (3,083 dev rows)

The derived data remains subject to the upstream licenses. In particular,
WikiMatrix rows are CC-BY-SA-4.0: redistribution of a derived dataset must
preserve attribution and share-alike terms. This repository does not
relicense the data.

## Base model

| Model | License | Upstream |
|---|---|---|
| google/mt5-base | Apache-2.0 | https://huggingface.co/google/mt5-base |

The combined model retains mT5's copyright, NOTICE and patent terms. See
`LICENSE-MODEL`.

## Evaluation data (not used for training)

| Dataset | License | Upstream |
|---|---|---|
| FLORES+ dev/devtest | CC-BY-SA-4.0 | https://huggingface.co/datasets/facebook/flores |
| IN22 Gen/Conv | CC-BY-4.0 (check upstream) | https://huggingface.co/datasets/ai4bharat/IN22-Gen |

Evaluation sets are decontaminated from training by exact source match.

## Teacher model used for optional synthetic data

| Model | License | Upstream |
|---|---|---|
| google/madlad400-3b-mt | Apache-2.0 | https://huggingface.co/google/madlad400-3b-mt |

MADLAD-400-3B was used as a teacher for Japanese→Bengali synthetic data in the
research track. Synthetic rows added to a future release mix must be labelled
with their provenance and the teacher's Apache-2.0 notice.

## Explicitly excluded from the release artifact

| Source/model | Reason |
|---|---|
| Samanantar | CC-BY-NC-4.0 (non-commercial) |
| NLLB-200 / NLLB-600M | CC-BY-NC-4.0 (non-commercial) |
| BPCC rows with unclear source-level licensing | provenance not verified |
| AI-generated Arena/curated bn–ja rows with undetermined license | research only |
| 500k research adapter | trained on the above research mixture |

## Citation

If you use the release adapter or data, please cite Anukom and the upstream
corpora:

- Anuvaad: https://opus.nlpl.eu/Anuvaad.php
- ALT: https://opus.nlpl.eu/ALT.php
- WikiMatrix: https://opus.nlpl.eu/WikiMatrix.php
- mT5: Xue et al., "mT5: A massively multilingual pre-trained text-to-text
  transformer", NAACL 2021.
- FLORES+: https://huggingface.co/datasets/facebook/flores
