"""Anukom MVP demo — EN/ZH/JA/KO -> Bangla translation.

Two engines: the trained Apache-2.0 mT5-base + LoRA adapter (default) and the
NLLB-200-distilled-600M CTranslate2 research baseline (CC-BY-NC, not for release).
"""

from __future__ import annotations

import os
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
MT5_ADAPTER_DIR = os.getenv(
    "ANUKOM_MT5_ADAPTER_DIR", str(ROOT / "kaggle" / "output-mt5-clean" / "anukom-clean-v1")
)

ENGINE_MT5 = "mT5-clean (Apache-2.0)"
ENGINE_NLLB = "NLLB-600M (research, non-commercial)"
ENGINE_CHOICES = [ENGINE_MT5, ENGINE_NLLB]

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


@lru_cache(maxsize=2)
def get_translator(engine: str):
    if engine == ENGINE_NLLB:
        return Translator(
            model_dir=MODEL_DIR,
            tokenizer_dir=TOKENIZER_DIR,
            lid_model=LID_MODEL,
            device="cpu",
            compute_type="int8",
            beam_size=4,
            max_length=256,
        )
    return MT5Translator(
        model_dir=MT5_DIR,
        adapter_dir=MT5_ADAPTER_DIR,
        device=os.getenv("ANUKOM_MT5_DEVICE", "cpu"),
        num_beams=2,
        lid_model=LID_MODEL,
    )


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


def translate(text: str, src_lang: str, engine: str = ENGINE_MT5, replacements: str = ""):
    text = (text or "").strip()
    if not text:
        return "", "—", "কিছু লিখুন / paste some text."

    try:
        result = get_translator(engine).translate(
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

- **ডিফল্ট ইঞ্জিন:** প্রশিক্ষিত `mT5-base + LoRA` (Apache-2.0) — FLORES chrF++ en 22.58 / zh 18.74 / ja 19.45 / ko 18.53
- backup ইঞ্জিন: `NLLB-200-distilled-600M` CT2 INT8 (CC-BY-NC-4.0, research-only)
"""
        )

        with gr.Row():
            with gr.Column():
                src_lang = gr.Dropdown(
                    choices=LANG_CHOICES, value="auto", label="Source language"
                )
                engine = gr.Dropdown(
                    choices=ENGINE_CHOICES, value=ENGINE_MT5, label="Engine"
                )
                inp = gr.Textbox(
                    label="Source text",
                    placeholder="Type or paste English / Chinese / Japanese / Korean text…",
                    lines=8,
                )
                replacements = gr.Textbox(
                    label="Post-replace rules (optional, one per line: wrong => right)",
                    placeholder="ফৌজবাড়ি => জ্বালামুখ\nআউটরায়েল পাহাড়ের => ক্যালডেরার বাইরের পর্বতবলয়ের (সোমা)",
                    lines=3,
                )
                with gr.Row():
                    btn = gr.Button("Translate → বাংলা", variant="primary")
                    clear = gr.Button("Clear")
            with gr.Column():
                out = gr.Textbox(label="Bangla translation", lines=8)
                meta = gr.Textbox(label="Info", lines=3, interactive=False)
                status = gr.Textbox(label="Status", lines=1, interactive=False)

        EXAMPLES_WITH_ENGINE = [[t, lang, ENGINE_MT5, rep] for t, lang, rep in EXAMPLES]

        gr.Examples(
            examples=EXAMPLES_WITH_ENGINE,
            inputs=[inp, src_lang, engine, replacements],
            label="Examples",
        )

        io = dict(inputs=[inp, src_lang, engine, replacements], outputs=[out, meta, status])
        btn.click(fn=translate, **io)
        inp.submit(fn=translate, **io)
        clear.click(
            fn=lambda: ("", "auto", ENGINE_MT5, "", "", "—", ""),
            outputs=[inp, src_lang, engine, replacements, out, meta, status],
        )

        gr.Markdown(
            """
**Notes**
- Numbers/names/code are preserved best-effort; warnings show when entity check fails.
- The mT5-clean engine is the best Apache-2.0 track model so far (5,200-step clean-mix LoRA). NLLB engine is a non-commercial research baseline.
- Models may make mistakes. See `reports/STATUS.md` and `reports/ablation_plan.md`.
"""
        )
    return demo


if __name__ == "__main__":
    demo = build_demo()
    demo.queue(default_concurrency_limit=2).launch(
        server_name=os.getenv("ANUKOM_HOST", "127.0.0.1"),
        server_port=int(os.getenv("ANUKOM_PORT", "7860")),
        share=False,
    )
