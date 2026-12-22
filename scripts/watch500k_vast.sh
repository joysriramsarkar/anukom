#!/bin/bash
# Keep train_500k.py alive on the Vast instance; resume from latest checkpoint on crash.
cd /workspace
LOG=/workspace/watch500k.log
RESTARTS=0
echo "$(date) watchdog start" >> "$LOG"
while true; do
  if [ -f /workspace/TRAIN500K_DONE ]; then
    echo "$(date) DONE file found, watchdog exit" >> "$LOG"
    break
  fi
  if pgrep -f "python3 train_500k.py" > /dev/null; then
    # stale-progress guard: no log write for 30 min while process alive -> kill
    LAST=$(stat -c %Y /workspace/train500k.log 2>/dev/null || echo 0)
    NOW=$(date +%s)
    if [ $((NOW - LAST)) -gt 1800 ]; then
      echo "$(date) no progress for 30min, killing" >> "$LOG"
      pkill -f "python3 train_500k.py"
      sleep 10
    fi
  else
    CKPT=$(ls -d /workspace/ckpt500/checkpoint-* 2>/dev/null | sort -V | tail -1)
    echo "$(date) (re)start ${CKPT:-fresh} attempt $RESTARTS" >> "$LOG"
    if [ -n "$CKPT" ]; then
      nohup setsid python3 train_500k.py --resume "$CKPT" >> /workspace/train500k.log 2>&1 < /dev/null &
    else
      nohup setsid python3 train_500k.py >> /workspace/train500k.log 2>&1 < /dev/null &
    fi
    RESTARTS=$((RESTARTS + 1))
    if [ "$RESTARTS" -ge 5 ]; then
      echo "$(date) too many restarts, giving up" >> "$LOG"
      break
    fi
  fi
  sleep 30
done
