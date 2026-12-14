#!/bin/bash
# Terminate all Anukom training instances (tag Name=anukom-train).
set -euo pipefail
REGION="ap-southeast-2"

IDS="$(aws ec2 describe-instances --region "$REGION" \
  --filters 'Name=tag:Name,Values=anukom-train' 'Name=instance-state-name,Values=pending,running,stopping,stopped' \
  --query 'Reservations[].Instances[].InstanceId' --output text)"

if [ -z "${IDS// /}" ]; then
  echo "no running anukom-train instances"
  exit 0
fi
for id in $IDS; do
  echo "terminating $id"
  aws ec2 terminate-instances --region "$REGION" --instance-ids "$id" >/dev/null
done
