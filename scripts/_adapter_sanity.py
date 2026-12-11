"""Fast sanity check: adapter stats + one translation on CPU."""

import time

import torch
from peft import PeftModel
from safetensors.torch import load_file
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

torch.set_num_threads(8)

sd = load_file("kaggle/output/anukom-base-v1/adapter_model.safetensors")
tot = sum(v.numel() for v in sd.values())
nan = sum(int(torch.isnan(v).sum()) for v in sd.values())
print(f"adapter tensors={len(sd)} params={tot} nan={nan}")

tok = AutoTokenizer.from_pretrained("models/mt5-base", local_files_only=True)
base = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", local_files_only=True, dtype=torch.float32)
model = PeftModel.from_pretrained(base, "kaggle/output/anukom-base-v1", local_files_only=True).eval()

prompt = "translate English to Bengali: The government announced new measures to address the economic crisis."
t0 = time.time()
enc = tok(prompt, return_tensors="pt", truncation=True, max_length=256)
with torch.inference_mode():
    gen = model.generate(**enc, max_new_tokens=64, num_beams=2, no_repeat_ngram_size=3)
print("out:", tok.decode(gen[0], skip_special_tokens=True))
print(f"{time.time() - t0:.1f}s")
