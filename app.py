"""Anukom MVP demo — EN/ZH/JA/KO -> Bangla translation.

Research demo powered by NLLB-200-distilled-600M (CC-BY-NC). Not for commercial release.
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

from anukom.translation.pipeline import Translator  # noqa: E402

MODEL_DIR = os.getenv("ANUKOM_MODEL_DIR", str(ROOT / "models" / "nllb-600m-ct2"))
TOKENIZER_DIR = os.getenv("ANUKOM_TOKENIZER_DIR", str(ROOT / "models" / "nllb-600m"))
LID_MODEL = os.getenv("ANUKOM_LID_MODEL", str(ROOT / "models" / "lid" / "lid.176.ftz"))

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


@lru_cache(maxsize=1)
def get_translator() -> Translator:
    return Translator(
        model_dir=MODEL_DIR,
        tokenizer_dir=TOKENIZER_DIR,
        lid_model=LID_MODEL,
        device="cpu",
        compute_type="int8",
        beam_size=4,
        max_length=256,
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


def translate(text: str, src_lang: str, replacements: str = ""):
    text = (text or "").strip()
    if not text:
        return "", "—", "কিছু লিখুন / paste some text."

    try:
        result = get_translator().translate(
            text,
            src_lang=src_lang,
            post_replace=_parse_replacements(replacements),
        )
    except Exception as exc:  # noqa: BLE001
        return "", "error", f"Error: {exc}"

    lang_name = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}.get(
        result.source_lang, result.source_lang
    )
    info = f"Detected/source: {lang_name} ({result.source_lang}) → Bangla (bn)"
    if result.warnings:
        info += "\nWarnings: " + ", ".join(result.warnings)
    return result.text, info, "Done."


def build_demo() -> gr.Blocks:
    with gr.Blocks(title="Anukom — Bangla Translation MVP") as demo:
        gr.Markdown(
            """
# Anukom — বাংলা অনুবাদ MVP

**EN / ZH / JA / KO → Bangla** · CPU (CTranslate2 INT8) · beam 4

> Research demo. Engine: `NLLB-200-distilled-600M` (CC-BY-NC-4.0) — not for commercial release.
> The Apache-licensed mT5 track is still under training (see `reports/STATUS.md`).
"""
        )

        with gr.Row():
            with gr.Column():
                src_lang = gr.Dropdown(
                    choices=LANG_CHOICES, value="auto", label="Source language"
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
                meta = gr.Textbox(label="Info", lines=2, interactive=False)
                status = gr.Textbox(label="Status", lines=1, interactive=False)

        gr.Examples(examples=EXAMPLES, inputs=[inp, src_lang, replacements], label="Examples")

        btn.click(fn=translate, inputs=[inp, src_lang, replacements], outputs=[out, meta, status])
        inp.submit(fn=translate, inputs=[inp, src_lang, replacements], outputs=[out, meta, status])
        clear.click(
            fn=lambda: ("", "auto", "", "", "—", ""),
            outputs=[inp, src_lang, replacements, out, meta, status],
        )

        gr.Markdown(
            """
**Notes**
- Numbers/names/code are preserved best-effort; warnings show when entity check fails.
- Model may make mistakes. For release-quality (Apache-2.0) path, see the mT5 Track A plan in `master-plan.md`.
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
