#!/usr/bin/env python3
"""Build a Kaggle notebook version of the Anukom training script."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "kaggle" / "notebook"
OUT.mkdir(parents=True, exist_ok=True)

train = (ROOT / "kaggle" / "kernel" / "train.py").read_text(encoding="utf-8")
install = """!pip install -q peft==0.22.0 sacrebleu sentencepiece==0.2.0 protobuf==5.29.5
"""

nb = {
    "cells": [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Anukom — mT5-580M LoRA SFT (Kaggle T4)\n",
                "\n",
                "100k balanced en/zh/ja/ko → bn subset. Adapter + metrics are written to `/kaggle/working/`.\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": install.splitlines(keepends=True),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": train.splitlines(keepends=True),
        },
    ],
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}
(OUT / "onucom-tranning.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")

meta = {
    "id": "joysriramsarkar/onucom-tranning",
    "title": "onucom_tranning",
    "code_file": "onucom-tranning.ipynb",
    "language": "python",
    "kernel_type": "notebook",
    "is_private": True,
    "enable_gpu": True,
    "enable_tpu": False,
    "enable_internet": True,
    "dataset_sources": ["joysriramsarkar/anukom-data-v1"],
    "competition_sources": [],
    "kernel_sources": [],
}
(OUT / "kernel-metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote", OUT)
