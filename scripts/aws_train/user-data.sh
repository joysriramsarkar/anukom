#!/bin/bash
# Runs inside the EC2 GPU instance (Deep Learning AMI). Pulls code + data from
# S3, trains mT5-base LoRA on the balanced mix, uploads results, shuts down.
set -euxo pipefail

BUCKET="__BUCKET__"
RUN_ID="__RUN_ID__"
MAX_STEPS="__MAX_STEPS__"

exec > >(tee /var/log/anukom.log) 2>&1

# --- fetch code + data ---
aws s3 cp "s3://$BUCKET/code/anukom_repo.tgz" /tmp/anukom_repo.tgz
mkdir -p /home/ubuntu/anukom
tar xzf /tmp/anukom_repo.tgz -C /home/ubuntu/anukom
aws s3 cp "s3://$BUCKET/data/train_v1_balanced.jsonl" /home/ubuntu/anukom/data_balanced.jsonl
chown -R ubuntu:ubuntu /home/ubuntu/anukom

# --- deps: use the AMI's preinstalled torch; add the HF stack ---
if [ -x /opt/conda/bin/conda ]; then
  source /opt/conda/etc/profile.d/conda.sh
  conda activate pytorch 2>/dev/null || conda activate base
  pip install -q transformers accelerate peft datasets sacrebleu sentencepiece
  RUN_ENV="source /opt/conda/etc/profile.d/conda.sh && conda activate pytorch 2>/dev/null || conda activate base"
else
  python3 -m pip install -q --break-system-packages transformers accelerate peft datasets sacrebleu sentencepiece
  RUN_ENV="true"
fi

# --- train (as ubuntu, so files stay accessible) ---
sudo -u ubuntu -H bash -c "$RUN_ENV && cd /home/ubuntu/anukom && \
  PYTHONPATH=src python train/train_seq2seq.py \
    --model google/mt5-base --family mt5 \
    --train /home/ubuntu/anukom/data_balanced.jsonl \
    --method lora --lora-r 32 --lora-alpha 64 \
    --batch 8 --grad-accum 4 --lr 2e-5 \
    --max-steps $MAX_STEPS --max-length 256 \
    --gradient-checkpointing --bf16 \
    --out /home/ubuntu/runs/$RUN_ID"

# --- upload + shutdown ---
aws s3 sync "/home/ubuntu/runs/$RUN_ID" "s3://$BUCKET/runs/$RUN_ID"
aws s3 cp /var/log/anukom.log "s3://$BUCKET/runs/$RUN_ID/anukom.log"
shutdown -h now
