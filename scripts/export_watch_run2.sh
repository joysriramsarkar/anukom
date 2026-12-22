#!/bin/bash
# Runs on the Vast instance. Exports periodic checkpoint adapters and enforces
# a hard UTC cutoff so the remaining credit is not exhausted.
# After SOFT_AFTER, stops as soon as checkpoint-4000 is exported; otherwise
# keeps waiting until HARD_LIMIT.
LOG=/workspace/export_watch.log
SOFT_AFTER="${SOFT_AFTER:-050130}"
HARD_LIMIT="${HARD_LIMIT:-050600}"
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }

export_ckpt() {
  n=$1
  src=/workspace/ckpt_run2/checkpoint-$n
  dst=/workspace/export_ckpt$n
  if [ -f "$src/trainer_state.json" ] && [ -f "$src/adapter_model.safetensors" ] && [ -f "$src/adapter_config.json" ]; then
    sz=$(stat -c %s "$src/adapter_model.safetensors")
    if [ "$sz" -gt 50000000 ]; then
      rm -rf "$dst.tmp"
      mkdir -p "$dst.tmp"
      cp "$src/adapter_model.safetensors" "$dst.tmp/adapter_model.safetensors"
      cp "$src/adapter_config.json" "$dst.tmp/adapter_config.json"
      cp "$src/trainer_state.json" "$dst.tmp/trainer_state.json" 2>/dev/null || true
      rm -rf "$dst"
      mv "$dst.tmp" "$dst"
      sha256sum "$dst/adapter_model.safetensors" > "$dst/sha256.txt"
      touch "$dst/DONE"
      log "exported checkpoint-$n size=$sz"
      return 0
    fi
  fi
  return 1
}

log "export_watch2 start soft=$SOFT_AFTER hard=$HARD_LIMIT"
while true; do
  now=$(date -u +%H%M%S)
  for n in 3500 4000 4500; do
    if [ ! -f "/workspace/export_ckpt$n/DONE" ]; then
      export_ckpt $n || true
    fi
  done
  if [[ "$now" > "$SOFT_AFTER" ]] && [ -f /workspace/export_ckpt4000/DONE ]; then
    log "checkpoint-4000 exported after soft time, stopping"
    break
  fi
  if [[ "$now" > "$HARD_LIMIT" ]]; then
    log "hard limit reached"
    break
  fi
  sleep 5
done

log "cutoff reached, stopping watchdog and trainer"
pkill -f "watch_run2.sh" 2>/dev/null
sleep 1
pkill -f "train_run2.py" 2>/dev/null
sleep 3
pkill -9 -f "watch_run2.sh" 2>/dev/null
pkill -9 -f "train_run2.py" 2>/dev/null

final=""
for n in 4500 4000 3500; do
  src="/workspace/ckpt_run2/checkpoint-$n"
  if [ -f "$src/trainer_state.json" ] && [ -f "$src/adapter_model.safetensors" ] && [ -f "$src/adapter_config.json" ]; then
    sz=$(stat -c %s "$src/adapter_model.safetensors")
    if [ "$sz" -gt 50000000 ]; then
      final=$n
      break
    fi
  fi
done

if [ -n "$final" ]; then
  if [ ! -f "/workspace/export_ckpt$final/DONE" ]; then
    export_ckpt $final
  fi
  rm -rf /workspace/export_final
  cp -r "/workspace/export_ckpt$final" /workspace/export_final
  echo "$final" > /workspace/export_final/step.txt
  log "FINAL checkpoint-$final"
else
  log "NO CHECKPOINT FOUND"
fi
touch /workspace/STOPPED
log "stopped"
