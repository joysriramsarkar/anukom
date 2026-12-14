#!/bin/bash
# Launch the Anukom GPU training instance (requires EC2 G/VT quota > 0).
# Usage: bash scripts/aws_train/launch.sh [max_steps]
set -euo pipefail

REGION="${AWS_REGION_OVERRIDE:-ap-southeast-2}"
BUCKET="${ANUKOM_BUCKET:?set ANUKOM_BUCKET to your S3 bucket name}"
INSTANCE_TYPE="${INSTANCE_TYPE:-g5.2xlarge}"
KEY_NAME="anukom-aws"
SG_NAME="anukom-ssh"
PROFILE="anukom-ec2-profile"
MAX_STEPS="${1:-20000}"
RUN_ID="mt5-balanced-$(date +%Y%m%d-%H%M%S)"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

# --- refresh code snapshot in S3 ---
TARBALL="/tmp/anukom_repo.tgz"
tar czf "$TARBALL" -C "$ROOT" \
  --exclude=.venv --exclude=data --exclude=kaggle --exclude=.git \
  --exclude=checkpoints --exclude=models --exclude=__pycache__ \
  AGENTS.md pyproject.toml requirements-core.txt src scripts train eval configs docs \
  master-plan.md .gitignore app.py
aws s3 cp "$TARBALL" "s3://$BUCKET/code/anukom_repo.tgz" --region "$REGION"

# --- resolve latest DLAMI PyTorch (Ubuntu 24.04) ---
AMI="$(aws ec2 describe-images --region "$REGION" --owners amazon \
  --filters 'Name=name,Values=Deep Learning OSS Nvidia Driver AMI GPU PyTorch*Ubuntu 24.04*' \
  --query 'reverse(sort_by(Images,&CreationDate))[0].ImageId' --output text)"
echo "AMI: $AMI"

# --- user data ---
USER_DATA="$(sed -e "s/__RUN_ID__/$RUN_ID/" -e "s/__MAX_STEPS__/$MAX_STEPS/" -e "s|__BUCKET__|$BUCKET|" "$ROOT/scripts/aws_train/user-data.sh")"

# --- launch ---
INSTANCE_ID="$(aws ec2 run-instances --region "$REGION" \
  --image-id "$AMI" \
  --instance-type "$INSTANCE_TYPE" \
  --key-name "$KEY_NAME" \
  --security-groups "$SG_NAME" \
  --iam-instance-profile "Name=$PROFILE" \
  --block-device-mappings '[{"DeviceName":"/dev/sda1","Ebs":{"VolumeSize":120,"VolumeType":"gp3"}}]' \
  --user-data "$USER_DATA" \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=anukom-train}]" \
  --query 'Instances[0].InstanceId' --output text)"

echo "RUN_ID:   $RUN_ID"
echo "INSTANCE: $INSTANCE_ID"
echo "LOG (after boot): ssh -i ~/.ssh/anukom_aws.pem ubuntu@<public-ip> 'tail -f /var/log/anukom.log'"
echo "OUTPUT:  s3://$BUCKET/runs/$RUN_ID/"
