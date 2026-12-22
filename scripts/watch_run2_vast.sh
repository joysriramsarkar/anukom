#!/bin/bash
# Keep train_run2.py alive on the RTX 5060 Ti Vast instance; resume from latest checkpoint on crash.
cd /workspace
LOG=/workspace/watch_run2.log
RESTARTS=0
echo "$(date) watchdog start" >> "$LOG"
while true; do
  if [ -f /workspace/TRAIN_RUN2_DONE ]; then
    echo "$(date) DONE file found, watchdog exit" >> "$LOG"
    break
  fi
  if pgrep -f "python3 train_run2.py" > /dev/null; then
    LAST=$(stat -c %Y /workspace/train_run2.log 2>/dev/null || echo 0)
    NOW=$(date +%s)
    if [ $((NOW - LAST)) -gt 1800 ]; then
      echo "$(date) no progress for 30min, killing" >> "$LOG"
      pkill -f "python3 train_run2.py"
      sleep 10
    fi
  else
    CKPT=$(ls -d /workspace/ckpt_run2/checkpoint-* 2>/dev/null | sort -V | tail -1)
    echo "$(date) (re)start ${CKPT:-fresh} attempt $RESTARTS" >> "$LOG"
    if [ -n "$CKPT" ]; then
      nohup setsid python3 train_run2.py --resume "$CKPT" >> /workspace/train_run2.log 2>&1 < /dev/null &
    else
      nohup setsid python3 train_run2.py >> /workspace/train_run2.log 2>&1 < /dev/null &
    fi
    RESTARTS=$((RESTARTS + 1))
    if [ "$RESTARTS" -ge 5 ]; then
      echo "$(date) too many restarts, giving up" >> "$LOG"
      break
    fi
  fi
  sleep 30
done
