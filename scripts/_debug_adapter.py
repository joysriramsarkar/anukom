import torch
from safetensors.torch import load_file
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from pathlib import Path

ROOT = Path("/home/joy/projects/onucom")
BASE = ROOT / "models" / "mt5-base"
ADAPTER = ROOT / "models" / "anukom-adapter-2500" / "adapter_model.safetensors"

print("== adapter stats ==")
sd = load_file(ADAPTER)
tot = 0
nans = 0
zeros = 0
for k, v in sd.items():
    tot += v.numel()
    nans += int(torch.isnan(v).sum())
    zeros += int((v == 0).sum())
print("tensors", len(sd), "params", tot, "nan", nans, "zeros", zeros)
for k in list(sd)[:4]:
    v = sd[k]
    print(k, tuple(v.shape), "min", float(v.min()), "max", float(v.max()), "mean", float(v.mean()))

print("\n== base model alone ==")
tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True)
model = AutoModelForSeq2SeqLM.from_pretrained(BASE, local_files_only=True, torch_dtype=torch.float32).eval()
for text in [
    "translate English to Bengali: The government announced new measures.",
    "translate Chinese to Bengali: 这是一个测试句子。",
]:
    enc = tok(text, return_tensors="pt", truncation=True, max_length=256)
    with torch.inference_mode():
        gen = model.generate(**enc, max_new_tokens=64, num_beams=2, no_repeat_ngram_size=3)
    print(text, "->", repr(tok.decode(gen[0], skip_special_tokens=True)))
