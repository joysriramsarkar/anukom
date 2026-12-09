"""fastText language identification wrapper (lid.176)."""

from __future__ import annotations

from pathlib import Path

import fasttext

DEFAULT_MODEL = Path(__file__).resolve().parents[3] / "models" / "lid" / "lid.176.ftz"

# fastText uses ISO 639-1-ish labels; map to our short codes.
LABEL_MAP = {
    "en": "en",
    "zh": "zh",
    "ja": "ja",
    "ko": "ko",
    "bn": "bn",
    "hi": "hi",
}


class LangId:
    def __init__(self, model_path: str | Path = DEFAULT_MODEL):
        self.model = fasttext.load_model(str(model_path))

    def predict(self, text: str) -> tuple[str, float]:
        text = " ".join(text.split())
        if not text:
            return "unknown", 0.0
        labels, scores = self.model.predict(text.replace("\n", " "), k=1)
        raw = labels[0].replace("__label__", "")
        return LABEL_MAP.get(raw, raw), float(scores[0])
