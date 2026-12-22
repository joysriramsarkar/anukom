#!/bin/bash
# Upload 500k gz + 500k-resume adapter to RTX 5060 Ti Vast instance with per-chunk retries.
set -u
PORT=48981; HOST=115.73.217.180
WORK=/home/joy/.cache/anukom_upload_r2
SRC_DATA=/home/joy/projects/onucom/data/sft_500k_v1.jsonl.gz
SRC_ADAPTER=/home/joy/projects/onucom/kaggle/output-sft-500k-resume/adapter_model.safetensors
SRC_CFG=/home/joy/projects/onucom/kaggle/output-sft-500k-resume/adapter_config.json
mkdir -p "$WORK/chunks"
rm -f "$WORK"/chunks/data_* "$WORK"/chunks/adapter_*
cp "$SRC_DATA" "$WORK/data.gz"
cp "$SRC_ADAPTER" "$WORK/adapter.safetensors"
split -b 2m -d -a 3 "$WORK/data.gz" "$WORK/chunks/data_"
split -b 2m -d -a 3 "$WORK/adapter.safetensors" "$WORK/chunks/adapter_"
echo "sizes: data $(stat -c %s "$WORK/data.gz"), adapter $(stat -c %s "$WORK/adapter.safetensors"), chunks $(ls "$WORK"/chunks | wc -l)"

ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 -p $PORT root@$HOST "mkdir -p /workspace/upload_r2" || true
ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 -p $PORT root@$HOST "ls /workspace/upload_r2 2>/dev/null" | sort > "$WORK/remote.txt" || true
ls "$WORK/chunks" | grep -vxFf "$WORK/remote.txt" > "$WORK/todo.txt" || true

upload_one() {
  f=$1; exp=$(stat -c '%s' "$WORK/chunks/$f")
  for try in 1 2 3 4 5 6 7 8 9 10; do
    timeout 120 scp -P $PORT -o StrictHostKeyChecking=no -o ConnectTimeout=15 "$WORK/chunks/$f" root@$HOST:/workspace/upload_r2/$f >/dev/null 2>&1
    got=$(ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 -p $PORT root@$HOST "stat -c '%s' /workspace/upload_r2/$f" 2>/dev/null)
    if [ "$got" = "$exp" ]; then echo "chunk $f OK"; return 0; fi
    echo "chunk $f retry $try got=$got exp=$exp"
  done
  echo "chunk $f FAILED"; return 1
}
export -f upload_one; export PORT HOST WORK

cat "$WORK/todo.txt" | xargs -P 10 -I{} bash -c 'upload_one {}'

echo "=== assemble ==="
scp -P $PORT -o StrictHostKeyChecking=no "$SRC_CFG" root@$HOST:/workspace/upload_r2/adapter_config.json >/dev/null 2>&1
ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 -p $PORT root@$HOST "\
  cd /workspace/upload_r2 && \
  mkdir -p /workspace/data /workspace/adapter500 && \
  cat data_* > /workspace/data/sft_500k_v1.jsonl.gz && \
  cat adapter_* > /workspace/adapter500/adapter_model.safetensors && \
  cp adapter_config.json /workspace/adapter500/ && \
  gunzip -f /workspace/data/sft_500k_v1.jsonl.gz && \
  stat -c '%s %n' /workspace/data/sft_500k_v1.jsonl /workspace/adapter500/adapter_model.safetensors /workspace/adapter500/adapter_config.json && \
  wc -l /workspace/data/sft_500k_v1.jsonl" 2>&1 | tail -5
echo "UPLOAD_R2_DONE"
