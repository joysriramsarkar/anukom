#!/bin/bash
set -e
DIR=/workspace/models/mt5-base
cd "$DIR"
TOTAL=2329735129
N=24
PART=$(( (TOTAL + N - 1) / N ))
mkdir -p parts
fetch_part() {
  i=$1
  start=$((i*PART))
  end=$((start+PART-1))
  if [ "$end" -ge "$TOTAL" ]; then end=$((TOTAL-1)); fi
  want=$((end-start+1))
  f=$(printf "parts/part_%02d" "$i")
  if [ -f "$f" ] && [ "$(stat -c %s "$f")" -eq "$want" ]; then echo "part $i exists OK"; return 0; fi
  for try in 1 2 3 4 5 6; do
    curl -sSL --retry 3 --connect-timeout 20 --max-time 600 --speed-time 30 --speed-limit 50000 -r "$start-$end" -o "$f" "https://huggingface.co/google/mt5-base/resolve/main/pytorch_model.bin" || true
    got=$(stat -c %s "$f" 2>/dev/null || echo 0)
    if [ "$got" -eq "$want" ]; then echo "part $i OK $got"; return 0; fi
    echo "part $i retry $try got=$got want=$want"
  done
  echo "part $i FAILED"
  return 1
}
export -f fetch_part
export TOTAL N PART
seq 0 $((N-1)) | xargs -P 12 -I{} bash -c 'fetch_part {}'
cat parts/part_* > pytorch_model.bin.new
mv pytorch_model.bin.new pytorch_model.bin
echo "final size: $(stat -c %s pytorch_model.bin)"
echo "MODEL_FETCH_DONE"
