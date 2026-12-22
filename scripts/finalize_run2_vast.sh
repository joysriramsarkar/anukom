#!/bin/bash
# Local driver: fetch saved checkpoint adapters from the Vast instance after the
# remote hard cutoff, verify checksums, download logs, and destroy the instance.
set -u
cd /home/joy/projects/onucom || exit 1
PORT=48981
HOST=115.73.217.180
INSTANCE=67250078
OUT="$PWD/kaggle/output-sft-500k-run2-ckpt"
OUT3500="$PWD/kaggle/output-sft-500k-run2-ckpt3500"
LOG="$PWD/reports/run2_finalize.log"
export PATH="$HOME/.local/bin:$PATH"
SSH_OPTS="-o StrictHostKeyChecking=no -o ConnectTimeout=10 -o ServerAliveInterval=5 -o ServerAliveCountMax=2"
ssh_cmd() { timeout 25 ssh $SSH_OPTS -p $PORT root@$HOST "$@"; }
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }

mkdir -p "$OUT" "$OUT3500"
log "finalize start"

download_ckpt() {
  rdir=$1
  ldir=$2
  for try in 1 2 3 4 5 6 7 8; do
    ok=1
    for f in adapter_model.safetensors adapter_config.json trainer_state.json sha256.txt; do
      timeout 180 scp $SSH_OPTS -P $PORT root@$HOST:"$rdir/$f" "$ldir/$f" >/dev/null 2>&1 || ok=0
    done
    if [ "$ok" = "1" ] && [ -s "$ldir/adapter_model.safetensors" ] && [ -s "$ldir/sha256.txt" ]; then
      exp=$(awk '{print $1}' "$ldir/sha256.txt" | head -1)
      got=$(sha256sum "$ldir/adapter_model.safetensors" | awk '{print $1}')
      if [ "$exp" = "$got" ]; then
        log "downloaded $rdir -> $ldir sha OK size=$(stat -c %s "$ldir/adapter_model.safetensors")"
        return 0
      fi
      log "sha mismatch for $rdir try=$try exp=$exp got=$got"
    else
      log "download incomplete for $rdir try=$try"
    fi
    sleep 5
  done
  log "DOWNLOAD FAILED for $rdir"
  return 1
}

# 1) Wait for checkpoint-3500 export (or STOPPED if quicker).
found3500=0
for i in $(seq 1 220); do
  if ssh_cmd "test -f /workspace/export_ckpt3500/DONE" >/dev/null 2>&1; then
    found3500=1
    break
  fi
  if ssh_cmd "test -f /workspace/STOPPED" >/dev/null 2>&1; then
    break
  fi
  sleep 30
done
if [ "$found3500" = "1" ]; then
  log "remote export_ckpt3500 ready, downloading backup"
  download_ckpt /workspace/export_ckpt3500 "$OUT3500" || true
  echo 3500 > "$OUT3500/step.txt"
fi

# 2) Wait for STOPPED.
stopped=0
for i in $(seq 1 60); do
  if ssh_cmd "test -f /workspace/STOPPED" >/dev/null 2>&1; then
    stopped=1
    break
  fi
  sleep 30
done
log "stopped=$stopped"

# 3) Download final export.
ok_final=0
if [ "$stopped" = "1" ]; then
  if download_ckpt /workspace/export_final "$OUT"; then
    ok_final=1
    timeout 60 scp $SSH_OPTS -P $PORT root@$HOST:/workspace/export_final/step.txt "$OUT/step.txt" >/dev/null 2>&1 || echo "unknown" > "$OUT/step.txt"
    log "final step.txt=$(cat "$OUT/step.txt")"
  fi
  # Logs for the record (small).
  timeout 90 scp $SSH_OPTS -P $PORT root@$HOST:/workspace/train_run2.log "$PWD/reports/run2_train_vast.log" >/dev/null 2>&1 || true
  timeout 60 scp $SSH_OPTS -P $PORT root@$HOST:/workspace/watch_run2.log "$PWD/reports/run2_watch_vast.log" >/dev/null 2>&1 || true
  timeout 60 scp $SSH_OPTS -P $PORT root@$HOST:/workspace/export_watch.log "$PWD/reports/run2_export_watch.log" >/dev/null 2>&1 || true
fi

# 4) Destroy instance if final adapter verified.
if [ "$ok_final" = "1" ]; then
  log "destroying instance $INSTANCE"
  vastai destroy instance "$INSTANCE" -y >> "$LOG" 2>&1
  log "destroy rc=$?"
else
  log "NOT DESTROYING: final adapter not verified (backup3500=$found3500)"
fi
date -u +%FT%TZ >> "$LOG"
vastai show user --raw 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print('remaining credit:', round(d.get('credit',0),4))" | tee -a "$LOG"
log "FINALIZE_DONE"
