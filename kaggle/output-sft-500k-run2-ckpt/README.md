---
base_model: google/mt5-base
library_name: peft
license: apache-2.0
---

# Anukom mT5-base LoRA — SFT 500k run2 (checkpoint-4000)

LoRA adapter (`r=32`, `alpha=64`) for `google/mt5-base`, resuming from
`kaggle/output-sft-500k-resume` and trained 4,000 additional steps on
`data/sft_500k_v1.jsonl` (effective batch 32 = 8 × 4 grad accumulation, lr 2e-5
cosine, warmup 100, fp32, gradient checkpointing, max_grad_norm 1.0).

- Cumulative SFT steps: 23,375 (100k resume 9,375 + 500k 10,000 + this run 4,000)
- GPU: RTX 5060 Ti 16GB, 1.14 s/it, ~1h16m, final loss ~2.71
- Adapter weights: `adapter_model.safetensors` (SHA-256
  `b879eea34d084c3178c77c39eb080229474fdf1c36f10b4fc927e39a0f4d5c9c`)

## Evaluation (FLORES+ devtest, 200 sentences per language, 800 total, NFC)

| lang | chrF++ | BLEU | COMET (wmt22-comet-da) |
|---|---:|---:|---:|
| en | 22.88 | 3.45 | 0.6760 |
| zh | 20.59 | 1.62 | 0.6393 |
| ja | 21.43 | 1.81 | 0.6323 |
| ko | 20.20 | 1.77 | 0.6201 |
| **ALL** | **21.27** | **2.21** | **0.6420** |

Scores use NFC-normalized Bengali predictions (precomposed ড়/ঢ়/য়), matching
the FLORES references; COMET is unchanged by NFC normalization. Previous
500k-resume (10k steps) under the same NFC evaluation: ALL chrF++ 20.52,
BLEU 1.85, COMET 0.6388. Details: `reports/comet_500k_run2_4000.md`.

## Usage

```python
import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, T5Tokenizer

tok = T5Tokenizer.from_pretrained("google/mt5-base")
base = AutoModelForSeq2SeqLM.from_pretrained("google/mt5-base", torch_dtype=torch.float32)
model = PeftModel.from_pretrained(base, "kaggle/output-sft-500k-run2-ckpt").eval()

src = "translate English to Bengali: " + "Hello, how are you?"
enc = tok(src, return_tensors="pt")
out = model.generate(**enc, max_new_tokens=128, num_beams=2, no_repeat_ngram_size=3)
print(tok.decode(out[0], skip_special_tokens=True))
```
