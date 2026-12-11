"""Verify NLLB tokenizer language-token behaviour before the Kaggle run."""

from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M")
ben = tok.convert_tokens_to_ids("ben_Beng")
eng = tok.convert_tokens_to_ids("eng_Latn")
print("ben_Beng id", ben, "eng_Latn id", eng, "pad", tok.pad_token_id, "eos", tok.eos_token_id)

tok.src_lang = "eng_Latn"
src = tok("The government announced new measures.", max_length=32, truncation=True)
print("src ids head", src["input_ids"][:4], "decoded", tok.decode(src["input_ids"][:2]))

tok.src_lang = "ben_Beng"
lbl = tok("সরকার নতুন পদক্ষেপ ঘোষণা করেছে।", max_length=32, truncation=True)
print("label ids head", lbl["input_ids"][:4], "decoded", tok.decode(lbl["input_ids"][:2]))
print("label starts with ben:", lbl["input_ids"][0] == ben)
print("src starts with eng:", src["input_ids"][0] == eng)
