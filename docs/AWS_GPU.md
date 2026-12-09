# Anukom — AWS GPU plan ($200 credit)

**লক্ষ্য:** $১০০ + $১০০ = **$২০০** ক্রেডিটে teacher/student-এর প্রথম রাউন্ড চালানো।

## ১. খরচের হিসাব

| ইনস্ট্যান্স | GPU | On-demand (আনুমানিক) | Spot (আনুমানিক) | $২০০-এ |
|---|---|---:|---:|---:|
| `g5.xlarge` | A10G 24GB | ~$1.01/hr | ~$0.35–0.55/hr | ~২০০h / ৪০০h+ |
| **`g5.2xlarge`** | **A10G 24GB, 8 vCPU, 32GB** | **~$1.21/hr** | **~$0.45–0.70/hr** | **~১৬৫h / ৩০০h+** |
| `g5.4xlarge` | A10G 24GB, 16 vCPU, 64GB | ~$1.62/hr | ~$0.60–0.90/hr | ~১২৩h / ২২০h+ |
| `g6.2xlarge` | L4 24GB, 8 vCPU | ~$1.00/hr | ~$0.40–0.60/hr | ~২০০h / ৩৫০h+ |
| `p3.2xlarge` | V100 16GB | ~$3.06/hr | ~$1.00+/hr | কম; ১৬GB সীমিত |

**সুপারিশ:** `g5.2xlarge` spot, ২০০GB gp3 EBS। আমাদের প্রথম রাউন্ডের প্রয়োজন ~২০–৪০ GPU-ঘণ্টা; $২০০ অনেক বেশি যথেষ্ট।

> দাম region-ভেদে বদলায়; চালানোর আগে AWS pricing page-এ যাচাই করুন।

## ২. আগে যা লাগবে

1. **AWS CLI v2.32+** (ইনস্টল করার পর `aws login`)
2. Region (অ্যাকাউন্টের বর্তমান region)
3. **G-instance vCPU quota** — নতুন অ্যাকাউন্টে 0 থাকতে পারে। চেক:
   ```bash
   aws service-quotas get-service-quota \
     --service-code ec2 --quota-code L-DB2E81BA \
     --query 'Quota.Value'
   ```
   0 হলে increase request করুন (কয়েক ঘণ্টা লাগতে পারে)।
4. S3 bucket + IAM role (SSM + S3)।

## ৩. লগইনের পর সেটআপ (আমি চালাব)

```bash
export AWS_SDK_UA_APP_ID=AWSSkill-SageMaker
REGION=$(aws configure get region)
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)

# 1) S3 bucket
aws s3 mb "s3://anukom-${ACCOUNT}-${REGION}" --region "$REGION"

# 2) IAM role for EC2 (SSM + S3)
#    (trust policy: ec2.amazonaws.com; managed policies:
#     AmazonSSMManagedInstanceCore, AmazonS3FullAccess)
#    instance profile নাম: AnukomEC2Profile

# 3) Security group: inbound নেই; SSM Session Manager দিয়ে ঢুকব
# 4) Deep Learning AMI (Ubuntu 22.04) SSM parameter থেকে AMI ID
# 5) Spot g5.2xlarge + 200GB gp3 + instance profile
```

## ৪. ইনস্ট্যান্সে প্রথম কমান্ড

```bash
sudo apt update && sudo apt install -y git curl unzip
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
cd ~/anukom
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install torch --index-url https://download.pytorch.org/whl/cu124
uv pip install -r requirements-core.txt
uv pip install -r requirements-gpu.txt
nvidia-smi
```

## ৫. ডেটা ও চেকপয়েন্ট

```bash
# লোকাল → S3
aws s3 sync data/processed/ "s3://anukom-${ACCOUNT}-${REGION}/data/processed/"
aws s3 sync data/interim/ "s3://anukom-${ACCOUNT}-${REGION}/data/interim/"

# ইনস্ট্যান্সে
aws s3 sync "s3://anukom-${ACCOUNT}-${REGION}/data/processed/" ~/anukom/data/processed/
```

## ৬. নিরাপত্তা ও খরচ নিয়ন্ত্রণ

- SSH পোর্ট খুলবেন না; **SSM Session Manager** ব্যবহার করুন।
- ইনস্ট্যান্সে IAM role; access key হার্ডকোড নয়।
- Billing alarm: $১৫০-এ email।
- কাজ শেষে **terminate**; EBS snapshot দরকার হলে আলাদা করুন।
- Spot interruption: প্রতি ৫০০ স্টেপে checkpoint; resume script।

## ৭. প্রথম রাউন্ডের অর্ডার

1. `research_v0` / `research_v1` দিয়ে mT5-580M LoRA SFT।
2. FLORES+/IN22-এ মূল্যায়ন।
3. MADLAD-3B QLoRA teacher (গোল্ড + পরিষ্কার সমান্তরাল)।
4. Teacher synthetic ১–২M → student distillation।
5. Style SFT + DPO।

> $২০০-এ ৩–৪টি রাউন্ড সম্ভব, যদি spot ও checkpoint discipline মানা হয়।
