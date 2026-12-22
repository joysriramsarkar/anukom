"""Anukom MVP demo — EN/ZH/JA/KO -> Bangla translation.

Engines: trained Apache-2.0 mT5-base + LoRA adapters (500k run2 default, plus
500k-resume and mT5-clean for comparison) and the NLLB-200-distilled-600M
CTranslate2 research baseline (CC-BY-NC, not for release).
"""

from __future__ import annotations

import os
import threading
from functools import lru_cache

import gradio as gr

# Allow running as `python app.py` from repo root without installing the package.
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from anukom.translation.mt5_adapter import MT5Translator  # noqa: E402
from anukom.translation.pipeline import Translator  # noqa: E402

MODEL_DIR = os.getenv("ANUKOM_MODEL_DIR", str(ROOT / "models" / "nllb-600m-ct2"))
TOKENIZER_DIR = os.getenv("ANUKOM_TOKENIZER_DIR", str(ROOT / "models" / "nllb-600m"))
LID_MODEL = os.getenv("ANUKOM_LID_MODEL", str(ROOT / "models" / "lid" / "lid.176.ftz"))
MT5_DIR = os.getenv("ANUKOM_MT5_DIR", str(ROOT / "models" / "mt5-base"))

ENGINE_MT5_RUN2 = "mT5 500k run2 (research-only)"
ENGINE_MT5_RESUME = "mT5 500k resume (research-only)"
ENGINE_MT5_CLEAN = "mT5-clean 171k (research-only)"
ENGINE_NLLB = "NLLB-600M (research, non-commercial)"
ENGINE_CHOICES = [ENGINE_MT5_RUN2, ENGINE_MT5_RESUME, ENGINE_MT5_CLEAN, ENGINE_NLLB]

# engine label -> (PEFT adapter name, adapter directory)
MT5_ADAPTERS = {
    ENGINE_MT5_RUN2: (
        "default",
        os.getenv(
            "ANUKOM_MT5_ADAPTER_DIR",
            str(ROOT / "kaggle" / "output-sft-500k-run2-ckpt"),
        ),
    ),
    ENGINE_MT5_RESUME: (
        "resume",
        os.getenv(
            "ANUKOM_MT5_RESUME_ADAPTER_DIR",
            str(ROOT / "kaggle" / "output-sft-500k-resume"),
        ),
    ),
    ENGINE_MT5_CLEAN: (
        "clean",
        os.getenv(
            "ANUKOM_MT5_CLEAN_ADAPTER_DIR",
            str(ROOT / "kaggle" / "output-mt5-clean" / "anukom-clean-v1"),
        ),
    ),
}

LANG_CHOICES = [
    ("Auto detect", "auto"),
    ("English", "en"),
    ("Chinese (Simplified)", "zh"),
    ("Japanese", "ja"),
    ("Korean", "ko"),
]

EXAMPLES = [
    ["The government announced new measures to tackle the economic crisis.", "auto", ""],
    ["This feature is currently available only in selected regions.", "auto", ""],
    ["Please review the warnings carefully before using this product.", "auto", ""],
    ["该功能目前仅对部分地区开放。", "auto", ""],
    ["付款完成后，我们会向您发送确认邮件。", "auto", ""],
    ["ご利用前に必ず注意事項をご確認ください。", "auto", ""],
    ["お支払いが完了すると、確認メールをお送りします。", "auto", ""],
    ["결제가 완료되면 확인 이메일을 보내드립니다.", "auto", ""],
    ["이 기능은 현재 일부 지역에서만 사용할 수 있습니다.", "auto", ""],
]

_MT5_LOCK = threading.Lock()


@lru_cache(maxsize=1)
def get_mt5_translator() -> MT5Translator:
    """Load mT5-base once and attach all LoRA adapters to the shared base."""
    run2_name, run2_dir = MT5_ADAPTERS[ENGINE_MT5_RUN2]
    translator = MT5Translator(
        model_dir=MT5_DIR,
        adapter_dir=run2_dir,
        device=os.getenv("ANUKOM_MT5_DEVICE", "cpu"),
        num_beams=2,
        lid_model=LID_MODEL,
    )
    for engine, (adapter_name, adapter_dir) in MT5_ADAPTERS.items():
        if adapter_name != run2_name:
            translator.load_adapter(adapter_name, adapter_dir)
    translator.set_adapter(run2_name)
    return translator


@lru_cache(maxsize=1)
def get_nllb_translator() -> Translator:
    return Translator(
        model_dir=MODEL_DIR,
        tokenizer_dir=TOKENIZER_DIR,
        lid_model=LID_MODEL,
        device="cpu",
        compute_type="int8",
        beam_size=4,
        max_length=256,
    )


def get_translator(engine: str):
    if engine == ENGINE_NLLB:
        return get_nllb_translator()
    return get_mt5_translator()


def _parse_replacements(raw: str) -> dict[str, str]:
    rules: dict[str, str] = {}
    for line in (raw or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=>" in line:
            left, right = line.split("=>", 1)
        elif "=" in line:
            left, right = line.split("=", 1)
        else:
            continue
        left, right = left.strip(), right.strip()
        if left:
            rules[left] = right
    return rules


def translate(text: str, src_lang: str, engine: str = ENGINE_MT5_RUN2, replacements: str = ""):
    text = (text or "").strip()
    if not text:
        return "", "—", "কিছু লিখুন / paste some text."

    try:
        if engine == ENGINE_NLLB:
            result = get_nllb_translator().translate(
                text,
                src_lang=src_lang,
                post_replace=_parse_replacements(replacements),
            )
        else:
            adapter_name = MT5_ADAPTERS.get(engine, MT5_ADAPTERS[ENGINE_MT5_RUN2])[0]
            with _MT5_LOCK:
                mt5 = get_mt5_translator()
                mt5.set_adapter(adapter_name)
                result = mt5.translate(
                    text,
                    src_lang=src_lang,
                    post_replace=_parse_replacements(replacements),
                )
    except Exception as exc:  # noqa: BLE001
        return "", "error", f"Error: {exc}"

    lang_name = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}.get(
        result.source_lang, result.source_lang
    )
    info = f"Engine: {engine}\nDetected/source: {lang_name} ({result.source_lang}) → Bangla (bn)"
    if result.warnings:
        info += "\nWarnings: " + ", ".join(result.warnings)
    return result.text, info, "Done."


def build_demo() -> gr.Blocks:
    with gr.Blocks(title="Anukom — Bangla Translation MVP") as demo:
        gr.Markdown(
            """
# Anukom — বাংলা অনুবাদ MVP

**EN / ZH / JA / KO → Bangla**

- **ডিফল্ট ইঞ্জিন:** `mT5-base + LoRA 500k run2` — **research-only**, রিলিজের জন্য নয়।
- **রিলিজ ট্র্যাক:** license-clean ১৫৪k ডেটার নতুন adapter শীঘ্রই; কোড/অ্যাডাপ্টার CC0-1.0, weights Apache-2.0।
- **FLORES+ devtest (২০০/ভাষা, NFC):** chrF++ en **22.88** / zh **20.59** / ja **21.43** / ko **20.20** · ALL chrF++ **21.27**, COMET **0.6420**
- তুলনার জন্য পুরোনো অ্যাডাপ্টার (`500k resume`, `mT5-clean`) ও `NLLB-600M CT2 INT8` (research-only, COMET 0.8139) ড্রপডাউনে আছে।
"""
        )

        with gr.Row():
            with gr.Column():
                src_lang = gr.Dropdown(
                    choices=LANG_CHOICES, value="auto", label="Source language"
                )
                engine = gr.Dropdown(
                    choices=ENGINE_CHOICES, value=ENGINE_MT5_RUN2, label="Engine"
                )
                inp = gr.Textbox(
                    label="Source text",
                    placeholder="Type or paste English / Chinese / Japanese / Korean text…",
                    lines=8,
                )
                replacements = gr.Textbox(
                    label="Post-replace rules (optional, one per line: wrong => right)",
                    placeholder="ফৌজবাড়ি => জ্বালামুখ\nআউটরায়েল পাহাড়ের => ক্যালডেরার বাইরের পর্বতবলয়ের (সোমা)",
                    lines=3,
                )
                with gr.Row():
                    btn = gr.Button("Translate → বাংলা", variant="primary")
                    clear = gr.Button("Clear")
            with gr.Column():
                out = gr.Textbox(label="Bangla translation", lines=8)
                meta = gr.Textbox(label="Info", lines=3, interactive=False)
                status = gr.Textbox(label="Status", lines=1, interactive=False)

        EXAMPLES_WITH_ENGINE = [[t, lang, ENGINE_MT5_RUN2, rep] for t, lang, rep in EXAMPLES]

        gr.Examples(
            examples=EXAMPLES_WITH_ENGINE,
            inputs=[inp, src_lang, engine, replacements],
            label="Examples",
        )

        io = dict(inputs=[inp, src_lang, engine, replacements], outputs=[out, meta, status])
        btn.click(fn=translate, **io)
        inp.submit(fn=translate, **io)
        clear.click(
            fn=lambda: ("", "auto", ENGINE_MT5_RUN2, "", "", "—", ""),
            outputs=[inp, src_lang, engine, replacements, out, meta, status],
        )

        gr.Markdown(
            """
**Notes**
- Numbers/names/code are preserved best-effort; warnings show when entity check fails.
- mT5 engines share one base model; switching engines is fast. First request loads the model (~15s).
- Scores are on the 800-sentence FLORES+ subset (200 per language), NFC-normalized. Models may make mistakes.
- 500k mT5 adapters and NLLB are research-only (NLLB is CC-BY-NC-4.0); the release track is the clean-data adapter described in `MODEL_CARD.md`.
"""
        )
    return demo


if __name__ == "__main__":
    demo = build_demo()
    demo.queue(default_concurrency_limit=1).launch(
        server_name=os.getenv("ANUKOM_HOST", "127.0.0.1"),
        server_port=int(os.getenv("ANUKOM_PORT", "7860")),
        share=False,
    )
