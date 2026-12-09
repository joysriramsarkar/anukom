#!/usr/bin/env bash
# Quick read-only check of Anukom's AWS readiness.
set -uo pipefail
export AWS_SDK_UA_APP_ID=AWSSkill-SageMaker
REGION="${AWS_REGION:-$(aws configure get region)}"
echo "account: $(aws sts get-caller-identity --query Account --output text 2>/dev/null)"
echo "region : $REGION"

echo -n "EC2    : "
if aws ec2 describe-vpcs --region "$REGION" --max-items 1 >/dev/null 2>&1; then echo OK; else echo "NOT ACTIVE"; fi

echo -n "S3     : "
if aws s3api list-buckets >/dev/null 2>&1; then echo OK; else echo "NOT ACTIVE"; fi

echo -n "G quota: "
aws service-quotas get-service-quota --service-code ec2 --quota-code L-DB2E81BA \
  --region "$REGION" --query 'Quota.Value' --output text 2>/dev/null || echo "?"
