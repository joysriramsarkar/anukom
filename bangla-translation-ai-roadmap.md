# বাংলা অনুবাদ AI — সংক্ষিপ্ত ও বিস্তারিত রূপরেখা

এই নথিটি একটি ছোট (৩০০–৬০০M প্যারামিটার), সিঙ্গেল-টাস্ক, বহুভাষিক-থেকে-বাংলা নিউরাল মেশিন ট্রান্সলেশন (NMT) মডেল তৈরির পূর্ণ পাইপলাইন বর্ণনা করে। লক্ষ্য: **ইংরেজি, চীনা, জাপানি, কোরিয়ান (এবং অন্যান্য প্রধান ভাষা) থেকে প্রাঞ্জল, স্বাভাবিক, মানক চলিত বাংলায় অনুবাদ**। মডেল কোনো আলোচনা, কোড, যুক্তি বা সৃষ্টিশীল লেখা করবে না—কেবল অনুবাদ।

---

## ১. আর্কিটেকচার নির্বাচন

| আর্কিটেকচার | কেন উপযুক্ত | প্রস্তাবিত বেস মডেল |
|--------------|--------------|----------------------|
| **Encoder–Decoder Transformer** (T5 / mBART / NLLB kiểu) | উৎস ভাষা বোঝা (Encoder) + বাংলা জেনারেশন (Decoder) আলাদা করে মডেল করলে অনুবাদের গুণামাত্রা সর্বোচ্চ | **MADLAD-400-3B-MT** (Teacher) → **mT5-base / NLLB-200-distilled-600M** (Student init) |
| Decoder-only (Llama/Qwen + LoRA) | জেনারেশন দক্ষ, ইনস্ট্রাকশন টিউনিং সহজ | শুধু ফলব্যাক হিসেবে; এনকোডার-ডিকোডার থেকে একটু পিছিয়ে পড়ে |

**সিদ্ধান্ত:** প্রথমে **MADLAD-400-3B-MT** কে টিচার হিসেবে ব্যবহার করে সিনথেটিক ডেটা বানাবো, তারপর **mT5-base (580M)** বা **NLLB-600M** কে হাফ-প্রেসিশন (FP16/bf16) + LoRA / QLoRA দিয়ে ফাইন-টিউন করব। চূড়ান্তে নলেজ ডিসটিলেশন করে ৩০০–৫০০M আকারের স্টুডেন্ট মডেল বানাবো।

---

## ২. ডেটা স্ট্র্যাটেজি (সবচেয়ে গুরুত্বপূর্ণ)

### ২.১ উৎস ও টার্গেট জোড়া (Parallel Corpus)

| ভাষা জোড়া | লক্ষ্য (প্রাথমিক) | প্রাথমিক উৎস |
|------------|------------------|---------------|
| English → Bengali | ২–৫ লক্ষ | BPCC, Samanantar, OPUS, WikiMatrix, Flores-200 |
| Chinese → Bengali | ৫০K–১ লক্ষ | OPUS (UN, Europarl),backer→Bengali synthetic via Teacher |
| Japanese → Bengali | ৫০K–১ লক্ষ | JParaCrawl, Tatoeba, synthetic via Teacher |
| Korean → Bengali | ৫০K–১ লক্ষ | AI-Hub Korean-English + En→Bn → Ko→Bn pivot, synthetic via Teacher |
| French / German / Spanish / Russian → Bengali | ৫০K–২ লক্ষ | OPUS-100, WikiMatrix, synthetic |

> **নীতি:** কোটি কোটি নয়—**উচ্চ-মানের** কয়েক লক্ষ জোড়াysis। মানের ফিল্টারিং: LASER/LaBSE স্কোর ≥ ১.০৬, দৈর্ঘ্য অনুপাত ০.৫–২.০, ডুপ্লিকেট ও HTML/টেমপ্লেট সরিয়ে।

### ২.২ সিনথেটিক ডেটা জেনারেশন (Chinese/Japanese/Korean → Bengali)

```
Source monolingual (e.g. 1M Japanese sentences)
        │
        ▼
Teacher Model (MADLAD-400-3B-MT, 8-bit quantized)
        │
        ▼
Generated Bengali translations
        │
        ▼
Quality Filtering:
  • Round-trip translation (Bn → Ja → Bn) semantic similarity (LaBSE > 0.9)
  • Length ratio check
  • COMET-QE score threshold
  • Optional: human spot-check 1-2%
        │
        ▼
High-confidence synthetic parallel corpus
```

এই পদ্ধতিতে প্রতিটি লো-রিসোর্স ভাষার জন্য ৫০K–৫০০K সিংথেটিক জোড়া খুব দ্রুত প্রাপ্য।

### ২.৩ বাংলা স্টাইল / প্রিয়রিটি ডেটাসেট (Monolingual + Style Pairs)

- **উৎস:** বাংলা একাডেমি কর্পাস, সংবাদপত্র (প্রথম আলো, কালের কণ্ঠ, आनন্দবাজার), উইকিপিডিয়া, সরকারি নথি, বাংলা সাহিত্য (কপিরাইট-মুক্ত), টেক/বিজ্ঞান অনুবাদ।
- **ফরম্যাট:** `(source_lang, source_text, target_bengali, style_tag)` — স্টাইল ট্যাগ: `formal`, `journalistic`, `conversational`, `technical`, `literary`, `academic`।
- **উদ্দেশ্য:** ডিকোডারকে "প্রাঞ্জল চলিত বাংলা" শিখানো, আক্ষরিক অনুবাদ এড়ানো।

### ২.৪ ডেটা প্রসেসিং পাইপলাইন

```python
# pseudo-code
def clean_pair(src, tgt, src_lang, tgt_lang="bn"):
    src = normalize_unicode(src)
    tgt = normalize_unicode(tgt)
    if not length_ratio_ok(src, tgt): return None
    if has_excessive_html_or_template(src) or has_excessive_html_or_template(tgt): return None
    if laser_score(src, tgt) < 1.06: return None
    src = protect_entities(src)          # numbers, emails, URLs, codes, proper nouns
    tgt = protect_entities(tgt)
    return {"src": f"{src_lang} {src}", "tgt": f"ben_Beng {tgt}"}
```

---

## ৩. বাংলা অনুবাদ মানদণ্ড (Translation Style Guide)

এটি **প্রশিক্ষণ ডেটা, মূল্যায়ন, এবং ইনফারেন্স পোস্ট-প্রসেসিং**-এ একইভাবে বাধ্যতামূলক।

| নিয়ম | ವಿವರಣা | উদাহরণ (En → Bn) |
|-------|----------|-------------------|
| **সরলতা** | পরিচিত, সহজ শব্দ; জটিল সমাস এড়ানো | ❌ "শিক্ষার প্রাদানকারীতা" → ✅ "শিক্ষা দেওয়া" |
| **সাবলীলতা** | ইংরেজি বাক্যগঠন অনুকরণ না; বাংলা ভাষার প্রাকৃতিক শব্দ-क্রম | ❌ "তিনি সিদ্ধান্ত নিয়েছেন যে..." → ✅ "তিনি সিদ্ধান্ত নিয়েছেন" |
| **নির্ভুলতা** | মূল বক্তব্য, সংখ্যা, নাম, পারিভাষিক শব্দ অক্ষুণ্ণ | "2026 Salary: $50,000" → "২০২৬ সালের বেতন: ৫০,০০০ ডলার" |
| **প্রসঙ্গ-সামঞ্জস্য** | পূরবাপর বাক্যের সङ elongate सर्वনাম, পুরুষ, কারক一致 | "He saw her. She smiled." → "সে তাকে দেখল। সে হেসে উঠল।" (নন "তিনি") |
| **সংক্ষিপ্ততা** | filler শব্দ ("আসলে", "বোঝা যায় যে") এড়ানো | ❌ "এটি বোঝা যায় যে সে আসবেন" → ✅ "সে আসবেন" |
| **পারিভাষিক সামঞ্জস্য** | একই কনসেপ্টের জন্য একটি ফিক্সড বাংলা শব্দ | AI → "কৃত্রিম বুদ্ধিমত্তা" (সব জায়গায়) |
| **নাম-সংস্কৃতি** | ব্যক্তি/স্থান/সংগঠনের নাম ল্যাটিন বা বাংলা ফোনেটিক? নীতি: বিখ্যাত নাম ল্যাটিন, অন্য ফোনেটিক + মূল ল্যাটিন বেস الاتصالات | "OpenAI" → "OpenAI", "Tokyo" → "টোকিও (Tokyo)" |

**زبان রূপ:** নিরপেক্ষ প্রমিত চলিত বাংলা (সাধুভাষা না, অতিসংস্কৃত না, অতিঅংগরেজি না, পশ্চিমবঙ্গ+বাংলাদেশ উভয়ের বোধগম্য)।

---

## ৪. প্রশিক্ষণ পাইপলাইন (Step-by-Step)

### ধাপ ০: পরিবেশ ও টুলচেইন
```bash
# Core
python 3.10+
torch 2.3+ (CUDA 12.1/12.4)
transformers 4.42+
peft 0.11+
accelerate 0.31+
datasets 2.19+
sentencepiece
bitsandbytes 0.43+   # QLoRA
optuna               # hyperparameter search
wandb / tensorboard  # logging
```
**GPU:** ১×A100-80GB বা ২×A100-40GB (QLoRA-এ ৩B টিচার), ১×A10G/RTX-3090/4090 (৫০০M-৬০০M স্টুডেন্ট)। নেইতে RunPod / Lambda / HuggingFace Spaces / Colab Pro+।

---

### ধাপ ১: টিচার ইভ্যালুয়েশন (দিন ১-২)
```python
# 1000 sentences each from En, Zh, Ja, Ko → Bn
models = ["google/madlad400-3b-mt", "facebook/nllb-200-distilled-600M", "ai4bharat/indictrans2-en-bn"]
for m in models:
    translate_and_score(test_sets, m, metrics=["sacrebleu", "chrf++", "comet", "length_ratio"])
```
বেছে নাও: সবচেয়ে ভালো COMET + chrF++ + মানব স্পট-চেক স্কোর দেয়া মডেল। সম্ভবত **MADLAD-400-3B-MT**。

---

### ধাপ ২: টিচার LoRA / QLoRA ফাইন-টিউন (দিন ৩-৭)

**কনফিগ (YAML):**
```yaml
model:
  name: "google/madlad400-3b-mt"
  load_in_4bit: true
  bnb_4bit_compute_dtype: "bfloat16"
  bnb_4bit_quant_type: "nf4"

lora:
  r: 64
  alpha: 128
  dropout: 0.05
  target_modules: ["q", "k", "v", "o", "wi_0", "wi_1", "wo"]  # T5-style

training:
  method: "qlora"
  learning_rate: 2e-4
  num_train_epochs: 3
  per_device_train_batch_size: 2
  gradient_accumulation_steps: 16
  max_source_length: 512
  max_target_length: 512
  lr_scheduler_type: "cosine"
  warmup_ratio: 0.03
  weight_decay: 0.01
  fp16: false
  bf16: true
  gradient_checkpointing: true
  logging_steps: 50
  eval_steps: 500
  save_steps: 1000
  metric_for_best_model: "eval_comet"
  greater_is_better: true

data:
  train_file: "data/processed/train_multiling.jsonl"
  val_file: "data/processed/val_multiling.jsonl"
  language_sampling: "temperature"  # T=5 for balanced sampling
  temperature: 5.0
```

**ল্যাঙ্গুয়েজ-ব্যালেন্সড স্যাম্পলিং:** `datasets.interleave_datasets(..., probabilities=[0.4, 0.15, 0.15, 0.15, 0.15])` বা temperature-based sampling যাতে Englishপ্রাধান্যে চীনা/জাপানি/কোরিয়ান না চাপা যায়।

---

### ধাপ ৩: বাংলা-স্পেসিফিক ফাইন-টিউন (দিন ৮-১২)

এখন টিচার-ফাইন-টিউন্ড মডেল নেওয়া হবে (বা সরাসরি MADLAD-400) এবং **বাংলা-কেন্দ্রিক** ডেটা দিয়ে আরও ফাইন-টিউন:

- **ডেটা মিক্স:** ৫০% En→Bn (high-quality human), ২০% synthetic Zh/Ja/Ko→Bn, ১৫% বাংলা স্টাইল পেয়ার (monolingual denoising / back-translation), ১৫% অন্যান্য ভাষা।
- **লস ফাংশন:** Standard cross-entropy + **Label Smoothing 0.1** + **Unlikelihood loss** for hallucination penalty (optional)।
- **ইনস্ট্রাকশন টিউনিং (ঐচ্ছিক):** প্রম্পট ফরম্যাট `Translate {src_lang} to Bengali: {src_text}` → `{tgt_text}`।

---

### ধাপ ৪: নলেজ ডিসটিলেশন → ছোট স্টুডেন্ট (দিন ১৩-২০)

| পর্যায় | কাজ |
|------|-----|
| **৪.১** | ছোট এনকোডার-ডিকোডার ইনিশিয়ালাইজ: `google/mt5-base` (580M) বা `facebook/nllb-200-distilled-600M` (এখান থেকে বাংলা ছাড়া ভাষা হেড কেটে দাও) |
| **৪.২** | টিচার দিয়ে **সিকোয়েন্স-লেভেল ডিসটিলেশন**: বড় পারালেল+synthetic সেট (৫-১০M জোড়া) টিচার দিয়ে অনুবাদ করিয়ে `(src, teacher_tgt)` তৈরি করো। |
| **৪.৩** | স্টুডেন্টকে `(src, teacher_tgt)` দিয়ে ট্রেন করো (Standard CE loss)। ব্যাচ সাইজ বড় রাখো (gradient accum 32-64)। |
| **৪.৪** | (ঐচ্ছিক) **লজিট ডিসটিলেশন**: যদি টোকেনাইজার একই থাকে, টিচার লজিটের KL-divergence যোগ করো। |
| **৪.৫** |मानব-পরীক্ষিত ছোট সেট (৫-১০K) দিয়ে ফাইন-টিউন (Distillation + Human data mix)। |

**লক্ষ্য আকার:** ৩০০-৫০০M (Layer pruning + embedding tying + vocab reduction to Bengali+source langs only)।

---

### ধাপ ৫: কোয়ান্টাইজেশন ও এক্সপোর্ট (দিন ২১-২২)

| ফরম্যাট | আকার (৫০০M) | ইনফারেন্স স্পিড | গুণামাত্রা হ্রাস |
|---------|-------------|-----------------|----------------|
| FP16 / BF16 | ~১ GB | বেসলাইন | ০% |
| INT8 (dynamic) | ~৫০০ MB | ১.৫-২× | <০.৫ COMET |
| INT4 (GPTQ / AWQ) | ~২৫০ MB | ৩-৪× | ১-২ COMET (চেক করো) |

**প্রস্তাব:** **ONNX Runtime + INT8** আকারে এক্সপোর্ট করো (`optimum[onnxruntime]`)। এজ ডিভাইসে চলে।

```bash
optimum-cli export onnx --model ./student_model --task translation \
  --optimize O4 --quantize int8 --device cpu
```

---

## ৫. মূল্যায়ন প্রোটোকল (৪-স্তরীয়)

### ৫.১ অটোমেটেড মেট্রিক্স (CI/CD-এ চালাবে)
```python
metrics = {
    "sacrebleu": {"tokenize": "flores200"},
    "chrf++":    {"word_order": 2},
    "comet":     {"model": "Unbabel/wmt22-comet-da"},  # multilingual, supports bn
    "length_ratio": {},
    "coverage":  {}  # source tokens covered in target
}
```
**থ্রেশহোল্ড (Example):**
- COMET ≥ 0.82 (En→Bn), ≥ 0.75 (Zh/Ja/Ko→Bn)
- chrF++ ≥ 55
- Length ratio 0.85–1.15

### ৫.২ বেঞ্চমার্ক ডেটাসেট
- **FLORES-200** (devtest, all langs → bn) — ট্রেইনে ব্যবহার **না**।
- **IN22** (IndicTrans2 evaluation set) — En→Bn।
- **নিজস্বর狭義 Test Set**: ২০০০ বাক্য প্রতিটি ভাষা (En, Zh, Ja, Ko, Fr, De) — মানব অনুবাদ সহ।

### ৫.৩ মানব মূল্যায়ন (Minimum ৩ জন, ৫-পয়েন্ট লিকার্ট)
| মানদণ্ড | વેગ |
|--------|-----|
| অর্থের নির্ভুলতা (Accuracy) | ১-৫ |
| সাবলীলতা / স্বাভাবিকতা (Fluency) | ১-৫ |
| ব্যাকরণ (Grammar) | ১-৫ |
| প্রসঙ্গ সামঞ্জস্য (Context) | ১-৫ |
| বিশ্বস্ততা / হ্যালুসিনেশন অনুপস্থিতি (Faithfulness) | ১-৫ |

**অ্যাগ্রিগেশন:** Inter-annotator agreement (Krippendorff's α ≥ 0.67)। গড় স্কোর ≥ ৪.০ লক্ষ্য।

### ৫.৪ ডকুমেন্ট-লেভেল টেস্ট
- ৫০০-১০০০ শব্দের অনুচ্ছেদ/নিবন্ধ অনুবাদ করিয়ে:
  - কোরেফারেন্স (সর্বনাম সমাধান)
  - টার্মিনোলজি কনসিস্টেন্সি
  - অনুচ্ছেদ জোড়া মিল
  - ফরম্যাট ধরে রাখা (বুলেট, নম্বরিং, কোড ব্লক)

---

## ৬. ইনফারেন্স পাইপলাইন (Production-Ready)

```
Input Text
    │
    ▼
┌─────────────────────┐
│ 01 Input Processor  │  Unicode NFC, strip control chars, detect empty
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│ 02 Language Detector│  fastText lid.176 / CLD3 → ISO code (eng_Latn, zho_Hans...)
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│ 03 Text Segmenter   │  Pysbd / NLTK / IndicNLP sentence splitter (lang-aware)
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│ 04 Translation Core │  Encoder-Decoder model (batched, beam=4, length_penalty=1.0)
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│ 05 Context Manager  │  Sliding window: prepend previous 1-2 sentences as context
│                     │  Glossary lookup & forced decoding for protected terms
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│ 06 Post-Processor   │  Restore protected entities, fix punctuation spacing,
│                     │  ensure Bengali punctuation (।, ?, !), dedup spaces
└─────────┬───────────┘
          │
          ▼
    Output Bengali Text
```

**গ্লসারি / প্রটেক্টেড এন্টিটি:** JSON ফাইল `{ "Artificial Intelligence": "কৃত্রিম বুদ্ধিমত্তা", "OpenAI": "OpenAI", "GPT-4": "GPT-4" }` — ইনফারেন্সে `forced_bos_token_id` বা `prefix_allowed_tokens_fn` দিয়ে এনফোর্স করো।

**লং কনটেক্সট:** মডেলের `max_position_embeddings` ৫১২ হলে, ১২৮ টোকেন ওভারল্যাপ সহ স্লাইডিং উইন্ডো ব্যবহার করো।

---

## ৭. রিপো কাঠামো (GitHub)

```
bangla-translate/
├── .github/workflows/       # CI: lint, test, eval
├── configs/
│   ├── model.yaml
│   ├── training_teacher.yaml
│   ├── training_student.yaml
│   ├── distillation.yaml
│   └── eval.yaml
├── data/
│   ├── raw/                 # downloaded corpora (git-lfs or DVC)
│   ├── processed/           # cleaned, aligned, tokenized (parquet)
│   ├── synthetic/           # teacher-generated pairs
│   ├── style/               # Bengali style pairs
│   └── eval/                # FLORES, IN22, custom test sets
├── tokenizer/
│   ├── tokenizer.json       # SentencePiece BPE (shared or custom)
│   └── special_tokens_map.json
├── src/
│   ├── data/
│   │   ├── download.py
│   │   ├── clean.py
│   │   ├── align.py
│   │   ├── filter.py
│   │   └── synthesize.py    # teacher → synthetic pairs
│   ├── models/
│   │   ├── teacher.py
│   │   ├── student.py
│   │   └── architecture.py  # custom encoder-decoder if needed
│   ├── training/
│   │   ├── finetune.py
│   │   ├── distillation.py
│   │   ├── callbacks.py
│   │   └── utils.py
│   ├── translation/
│   │   ├── pipeline.py      # full pipeline class
│   │   ├── detect_lang.py
│   │   ├── segment.py
│   │   ├── glossary.py
│   │   └── postprocess.py
│   └── evaluation/
│       ├── metrics.py
│       ├── human_eval.py
│       └── benchmark.py
├── scripts/
│   ├── prepare_data.sh
│   ├── train_teacher.sh
│   ├── train_student.sh
│   ├── distill.sh
│   ├── evaluate.py
│   └── export_onnx.py
├── checkpoints/             # git-ignored, DVC-tracked
├── tests/
│   ├── test_pipeline.py
│   ├── test_quality.py
│   └── test_glossary.py
├── service/
│   ├── api.py               # FastAPI /serve endpoint
│   └── dockerfile
├── docs/
│   ├── architecture.md
│   ├── data_sources.md
│   ├── training_log.md
│   └── style_guide.md
├── pyproject.toml
├── requirements.txt
├── README.md
└── LICENSE                  # Apache-2.0 or MIT (check base model licenses)
```

---

## ৮. লাইসেন্স ও কমপ্লায়েন্স

| কম্পোনেন্ট | লাইসেন্স | বাণিজ্যিক ব্যবহার | টীকা |
|------------|----------|------------------|------|
| MADLAD-400-3B-MT | Apache-2.0 | ✅ | টিচার হিসেবে ব্যবহার OK |
| NLLB-200 | CC-BY-NC-4.0 | ❌ | কেবল রিসার্চ/বেঞ্চমার্ক |
| IndicTrans2 | MIT | ✅ | ডেটা ও মডেল উভয়েই মুক্ত |
| mT5 | Apache-2.0 | ✅ | স্টুডেন্ট ইনিট OK |
| BPCC / Samanantar | CC-BY-4.0 / Custom | ✅ (w/ attribution) | ডেটা লাইসেন্স যাচাই করো |
| OPUS | CC-BY / verschiedene | পরিস্থিতি অনুযায়ী | প্রতিটি কর্পাস আলাদা |

> **নियम:** সিনথেটিক ডেটা যদি Apache-2.0 টিচার থেকে আসে, তবে আউটপুটও Apache-2.0 মনে করা যায় (legal review করো)।

---

## ৯. টাইমলাইন (আনুমানিক)

| সপ্তাহ | মাইলস্টোন |
|--------|------------|
| ১-২ | ডেটা ডাউনলোড, ক্লিন, অ্যালাইন, ফিল্টার; টিচার বেঞ্চমার্ক |
| ৩-৪ | টিচার QLoRA ফাইন-টিউন (Multilingual → Bn) |
| ৫-৬ | বাংলা-স্পেসিফিক ফাইন-টিউন + স্টাইল মিক্স |
| ৭-৯ | স্টুডেন্ট ইনিট + সিকোয়েন্স-লেভেল ডিসটিলেশন (৫-১০M পেয়ার) |
| ১০ | মানব-ডেটা মিক্স ফাইন-টিউন + প্রুনিং/ভোকাব রিডাকশন |
| ১১ | INT8 কোয়ান্ট, ONNX এক্সপোর্ট, ল্যাটেন্সি বেঞ্চমার্ক |
| ১২ | ফুল ইভ্যাল (Auto + Human + Doc-level), ডকুমেন্টেশন, রিলিজ |

---

## ১০. কী দিয়ে শুরু করব (Action Items আজই)

1. **রিপো তৈরি:** `git init bangla-translate && cd $_`
2. **ডেটা স্ক্রিপ্ট লিখো:** `scripts/download_data.py` — BPCC, OPUS-100, FLORES, Tatoeba, MADLAD-400 monolingual (Zh/Ja/Ko)।
3. **টিচার ইভ্যাল স্ক্রিপ্ট:** `scripts/eval_teachers.py` — ১০০০ বাক্য En/Zh/Ja/Ko→Bn, COMET+chrF++ লগ করো।
4. **ট্রেনিং কনফিগ কমিট:** `configs/training_teacher.yaml` (QLoRA)।
5. **GPU বুক করো:** RunPod / Lambda / HF Spaces GPU (A100 80GB × 1 or A10G × 2)।
6. **স্টাইল গাইড ফাইনালাইজ:** `docs/style_guide.md` — ৫০+ উদাহরণ সহ (আক্ষরিক vs প্রাঞ্জল)।

---

## ১১. এক্সটেনশন ও ভবিষ্যত

- **LoRA Adapter per language:** যদি Ko→Bn কমজোর থাকে, শুধু Ko-এর জন্য ৮M প্যারামিটারের LoRA যোগ করো।
- **Document-level Encoder:** LongT5 / LED এনকোডার দিয়ে প্রসঙ্গ উইন্ডো বাড়াও।
- **Interactive Post-Editing UI:** ব্যবহারকারীর সংশোধন লগ করো → RLHF / DPO দিয়ে মডেল আপডেট।
- **On-device:** INT4 + ONNX Runtime Web / CoreML / MNN দিয়ে ব্রাউজার/মোবাইলে চলানো।

---

**শেষ নোট:** এই প্রজেক্টের সাফল্য **ডেটার গুণে ৮০%**, বাকি ২০% আর্কিটেকচার ও ট্রেনিং রেসিপি। প্রতিটি ভাষার জন্য ৫০K–১ লক্ষ *মাননিয়ন্ত্রিত* জোড়া পাওয়া গেলে ৩০০-৫০০M মডেলও বড় প্রpriteরীয়ারি সিস্টেমের সমকক্ষ ফল দিতে পারে। ফোকাস রাখো: **স্বচ্ছ ডেটা → ব্যালেন্সড ট্রেনিং → কঠোর মানব মূল্যায়ন → ছোট কোয়ান্টাইজড মডেল**।