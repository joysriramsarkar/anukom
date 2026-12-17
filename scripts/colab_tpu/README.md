# Colab TPU runs (torch_tpu backend)

The Colab TPU VM ships `torch_tpu` (PyTorch `PrivateUse1` "tpu" backend), so plain
PyTorch code runs on TPU with `torch.device("tpu")` -- no `torch_xla` needed
(the preinstalled `torch-xla` wheel may not match the runtime's torch).

```bash
colab new --tpu V5E1 -s tpu-train
colab upload -s tpu-train scripts/colab_tpu/tpu_smoke_train.py /content/tpu_smoke_train.py
colab upload -s tpu-train /tmp/slice.jsonl /content/slice.jsonl
# execute inside the kernel (the kernel owns the TPU; do not spawn a subprocess)
colab exec -s tpu-train -f /tmp/run_smoke.py
colab stop -s tpu-train
```

`tpu_smoke_train.py` trains mT5-base + LoRA on the TPU with periodic adapter +
optimizer checkpoints (`--ckpt-dir`), and resumes from the last saved step when
re-run with a larger `--steps`.

Measured on v5e1 (Dec 17 2026): batch 8, ~1.6 it/s eager, loss 18.6 -> 11.1 over
20 steps; checkpoint = 13.7 MB adapter + 27 MB optimizer state.
