# Andaaz Se — AWS Cloud Setup Guide (`ap-south-1` Mumbai)

This guide connects your local **Andaaz Se** Streamlit app to **Amazon S3**, **Amazon Transcribe**, **Amazon Bedrock**, and **Strands Agents** safely, using least-privilege IAM permissions and keeping costs as close to **$0** as possible.

> **Safety reminder:** Never commit `.env`, access keys, secret keys, session tokens, or promotional credit codes to GitHub or share them in chat.

---

## 1. Verify AWS Account & Redeem Hackathon Credits

AWS promotional credits are redeemed **only** inside the official AWS Console:

1. Sign in to the **AWS Management Console** and verify your account is fully activated.
2. Open **Billing and Cost Management Console** → **Credits** (also reachable via `https://settings.aws.com` → **Billing**).
3. Check if your **$100 promotional credit** is already listed under **Active credits**.
4. If not, click **Redeem credit**, enter the promotional code from your hackathon email, accept the Terms & Conditions, and confirm it now appears under **Active credits**.
5. *(Recommended)* Go to **Billing → Budgets → Create budget** and set a low-spend alert (e.g., **$5**, **$15**, **$50**).

---

## 2. Install & Configure AWS CLI (Windows PowerShell)

```powershell
winget install -e --id Amazon.AWSCLI
```

Restart PowerShell and verify:

```powershell
aws --version
```

---

## 3. Create a Private S3 Bucket in `ap-south-1` (Mumbai)

S3 and Amazon Transcribe **must** reside in the same region.

1. Open **Amazon S3 Console** → select region **Asia Pacific (Mumbai) `ap-south-1`**.
2. Click **Create bucket**.
3. Choose a globally unique name (e.g., `andaaz-se-<yourname>-ap-south-1`).
4. Keep **Block all public access** **ENABLED**.
5. Enable **Default encryption** (`SSE-S3` / `AES256`).
6. *(Cost-saving tip)* After creation, open **Management → Create lifecycle rule** to auto-expire objects under `andaaz-se/videos/` after **7 days** so temporary cooking videos never accumulate storage costs.

---

## 4. Enable Amazon Bedrock Model Access (`ap-south-1`)

1. Open **Amazon Bedrock Console** → ensure region is **Asia Pacific (Mumbai) `ap-south-1`**.
2. Open **Model access** (left sidebar) → enable **Amazon Nova Lite** (multimodal, low cost) and optionally **Amazon Nova Micro** (text-only, ultra low cost).
3. For `ap-south-1`, use the APAC cross-region inference profile ID:
   - Multimodal (recommended for text + vision): `apac.amazon.nova-lite-v1:0`
   - Text-only (ultra cheap option): `apac.amazon.nova-micro-v1:0`

---

## 5. Create a Least-Privilege IAM User (Never Use Root Keys)

1. Open **IAM Console → Users → Create user** (e.g., `andaaz-se-dev`).
2. Attach an inline policy like this (replace `<YOUR_BUCKET_NAME>`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["sts:GetCallerIdentity"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
      "Resource": "arn:aws:s3:::<YOUR_BUCKET_NAME>"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::<YOUR_BUCKET_NAME>/andaaz-se/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "transcribe:StartTranscriptionJob",
        "transcribe:GetTranscriptionJob",
        "transcribe:DeleteTranscriptionJob"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream",
        "bedrock:ListInferenceProfiles",
        "bedrock:ListFoundationModels"
      ],
      "Resource": "*"
    }
  ]
}
```

3. Configure your local CLI profile (preferred over putting raw keys inside `.env`):

```powershell
aws configure --profile andaaz-se
```
When prompted:
- Default region name: `ap-south-1`
- Default output format: `json`

Then activate the profile in PowerShell before running the app:

```powershell
$env:AWS_PROFILE = "andaaz-se"
```

---

## 6. Configure `.env` (No Secrets Needed if Using `AWS_PROFILE`)

Edit your local `.env` file (gitignored — copy from `.env.example` if needed):

```dotenv
AWS_REGION=ap-south-1
S3_BUCKET_NAME=<YOUR_BUCKET_NAME>
S3_UPLOAD_PREFIX=andaaz-se/videos

BEDROCK_MODEL_ID=apac.amazon.nova-lite-v1:0
BEDROCK_VISION_MODEL_ID=apac.amazon.nova-lite-v1:0

TRANSCRIBE_LANGUAGE_MODE=multi
TRANSCRIBE_PRIMARY_LANGUAGE=hi-IN
TRANSCRIBE_LANGUAGE_OPTIONS=hi-IN,en-IN

ENABLE_VISUAL_ANALYSIS=true
MAX_EXTRACTED_FRAMES=10
```

Leave `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_SESSION_TOKEN` **blank** when using `aws configure --profile andaaz-se`.

---

## 7. Test Safely Step by Step (PowerShell)

```powershell
cd c:\Users\LENOVO\.gemini\antigravity\scratch\andaaz-se
.\.venv\Scripts\Activate.ps1

# 1. Offline config check (0 network calls)
python scripts/test_aws.py

# 2. Free read-only connectivity check (STS + S3 head_bucket + Bedrock profiles)
$env:AWS_PROFILE = "andaaz-se"
python scripts/test_aws.py --check-aws

# 3. Tiny S3 round-trip (uploads, downloads, and deletes a ~60-byte JSON file)
python scripts/test_aws.py --test-s3 --allow-paid

# 4. Tiny Bedrock smoke test (1 short prompt)
python scripts/test_aws.py --test-bedrock --allow-paid

# 5. Transcribe smoke test (use a short 10-30s clip)
python scripts/test_aws.py --test-transcribe path\to\short_clip.mp4 --allow-paid
```

---

## 8. Run Andaaz Se & Switch to AWS Cloud Mode

```powershell
$env:AWS_PROFILE = "andaaz-se"
.\.venv\Scripts\streamlit.exe run app.py --server.port 8501
```

1. **Local Mock Mode** is always selected by default (zero AWS calls).
2. Switch the sidebar toggle to **AWS Cloud Mode** when ready.
3. On **Analyze Video**, confirm the cost-control checkboxes (for lowest cost, enable **Delete temporary uploaded video from S3 after processing**).

---

## 9. Cleanup & Stopping Costs

Because this architecture uses **zero EC2 instances, zero RDS databases, and zero always-on servers**, there are no idle compute charges:
- **Stop local app:** Press `Ctrl+C` in PowerShell.
- **S3 cleanup:** Delete temporary objects under `andaaz-se/videos/` (or let the 7-day lifecycle rule expire them), or delete the bucket when the hackathon ends.
- **IAM cleanup:** Deactivate/delete the `andaaz-se-dev` access key or user in IAM once done.
- **Monitor spend:** Check **AWS Billing → Bills / Cost Explorer / Credits** regularly.
