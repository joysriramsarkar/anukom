import json
import torch
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

tok = AutoTokenizer.from_pretrained("models/mt5-base")
print("pad:", tok.pad_token_id, "eos:", tok.eos_token_id, "decoder_start in tok:", getattr(tok, "decoder_start_token_id", None))
base = AutoModelForSeq2SeqLM.from_pretrained("models/mt5-base", torch_dtype=torch.float32)
print("base gen cfg decoder_start:", base.generation_config.decoder_start_token_id, "bos:", base.generation_config.bos_token_id, "eos:", base.generation_config.eos_token_id)
model = PeftModel.from_pretrained(base, "checkpoints/tiny_gate1_cpu")
print("peft gen cfg decoder_start:", model.generation_config.decoder_start_token_id)
model = model.cuda().eval()
rows = [json.loads(l) for l in open("data/interim/_tiny100_train.jsonl", encoding="utf-8")][:3]
for r in rows:
    enc = tok(["translate Japanese to Bengali: " + r["source"]], return_tensors="pt").to("cuda")
    with torch.inference_mode():
        g1 = model.generate(**enc, max_new_tokens=32, num_beams=4)
    print("\nSRC:", r["source"][:60])
    print("REF:", r["target"][:80])
    print("GEN default ids:", g1[0][:12].tolist())
    print("GEN default:", tok.decode(g1[0], skip_special_tokens=True)[:100])
    with torch.inference_mode():
        g2 = model.generate(**enc, max_new_tokens=32, num_beams=4, decoder_start_token_id=tok.pad_token_id)
    print("GEN explicit-pad:", tok.decode(g2[0], skip_special_tokens=True)[:100])
