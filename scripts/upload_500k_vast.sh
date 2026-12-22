#!/bin/bash
# Upload 500k dataset to Vast instance with per-chunk retries.
set -u
PORT=22402; HOST=ssh6.vast.ai
SRC=/home/joy/projects/onucom/data/sft_500k_v1.jsonl
WORK=/home/joy/.cache/anukom_upload_500k
mkdir -p "$WORK/chunks"

if [ ! -f /home/joy/projects/onucom/data/sft_500k_v1.jsonl.gz ]; then
  gzip -c "$SRC" > /home/joy/projects/onucom/data/sft_500k_v1.jsonl.gz
fi
cp /home/joy/projects/onucom/data/sft_500k_v1.jsonl.gz "$WORK/data.gz"
rm -f "$WORK"/chunks/data_*
split -b 2m -d -a 3 "$WORK/data.gz" "$WORK/chunks/data_"
echo "gz size: $(stat -c %s "$WORK/data.gz"), chunks: $(ls "$WORK"/chunks | wc -l)"

ssh -o StrictHostKeyChecking=no -p $PORT root@$HOST "ls /workspace/upload500 2>/dev/null" | sort > "$WORK/remote.txt" || true
ls "$WORK/chunks" | grep -vxFf "$WORK/remote.txt" > "$WORK/todo.txt" || true

upload_one() {
  f=$1; exp=$(stat -c '%s' "$WORK/chunks/$f")
  for try in 1 2 3 4 5 6 7 8; do
    timeout 120 scp -P $PORT -o StrictHostKeyChecking=no -o ConnectTimeout=15 "$WORK/chunks/$f" root@$HOST:/workspace/upload500/$f >/dev/null 2>&1
    got=$(ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 -p $PORT root@$HOST "stat -c '%s' /workspace/upload500/$f" 2>/dev/null)
    if [ "$got" = "$exp" ]; then echo "chunk $f OK"; return 0; fi
    echo "chunk $f retry $try got=$got exp=$exp"
  done
  echo "chunk $f FAILED"; return 1
}
export -f upload_one; export PORT HOST WORK

ssh -o StrictHostKeyChecking=no -p $PORT root@$HOST "mkdir -p /workspace/upload500" || true
cat "$WORK/todo.txt" | xargs -P 8 -I{} bash -c 'upload_one {}'

echo "=== verify ==="
ssh -o StrictHostKeyChecking=no -p $PORT root@$HOST "cd /workspace/upload500 && ls | wc -l; cat data_* > /workspace/data/sft_500k_v1.jsonl.gz; stat -c '%s' /workspace/data/sft_500k_v1.jsonl.gz" 2>&1 | tail -3
echo "UPLOAD500_DONE"
