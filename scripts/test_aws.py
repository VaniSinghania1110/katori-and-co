"""Independent AWS smoke-test CLI for Andaaz Se.

Safe by default:
- Without flags: runs OFFLINE config & credential chain inspection only (0 network calls).
- `--check-aws`: runs FREE read-only checks (STS identity, S3 head_bucket, Bedrock profiles).
- `--test-s3`: uploads, downloads, and deletes a tiny 60-byte JSON object (requires `--allow-paid`).
- `--test-bedrock`: sends a tiny prompt to verify BEDROCK_MODEL_ID (requires `--allow-paid`).
- `--test-transcribe <video>`: uploads & runs Transcribe on a clip (requires `--allow-paid`).

Never prints secrets, access keys, or promotional credit codes.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import get_settings
from services.aws_session import inspect_local_aws_config, verify_sts_identity
from services.bedrock_service import BedrockService
from services.s3_service import S3Service
from services.transcribe_service import TranscribeService
from utils.helpers import generate_job_id


def main() -> int:
    parser = argparse.ArgumentParser(description="Andaaz Se AWS integration tester (safe by default).")
    parser.add_argument("--check-aws", action="store_true", help="Run free read-only STS/S3/Bedrock checks.")
    parser.add_argument("--test-s3", action="store_true", help="Upload, read, and delete a tiny JSON test file in S3.")
    parser.add_argument("--test-bedrock", action="store_true", help="Test a tiny Bedrock text generation call.")
    parser.add_argument("--test-transcribe", type=str, default="", help="Path to short MP4/MOV clip to transcribe.")
    parser.add_argument("--allow-paid", action="store_true", help="Explicitly allow API calls that may incur tiny charges.")
    args = parser.parse_args()

    settings = get_settings(reload=True)
    print("=== Andaaz Se Offline AWS Configuration Check ===")
    report = inspect_local_aws_config(settings)
    print(json.dumps(report.model_dump(), indent=2))

    if not args.check_aws and not args.test_s3 and not args.test_bedrock and not args.test_transcribe:
        print("\nOffline check complete. No AWS calls were made.")
        print("Once AWS is configured, re-run with `--check-aws` for free read-only connectivity tests.")
        return 0

    if args.check_aws:
        print("\n=== Free Read-Only AWS Checks ===")
        sts_report = verify_sts_identity(settings)
        print("STS:", json.dumps(sts_report.model_dump(), indent=2))

        if not settings.missing_s3_config():
            print("S3:", json.dumps(S3Service(settings).check_bucket_access(), indent=2))
        else:
            print("S3: skipped (missing AWS_REGION or S3_BUCKET_NAME)")

        if settings.aws_region:
            print("Bedrock:", json.dumps(BedrockService(settings).check_model_availability(), indent=2))
        else:
            print("Bedrock: skipped (missing AWS_REGION)")

    needs_paid = args.test_s3 or args.test_bedrock or bool(args.test_transcribe)
    if needs_paid and not args.allow_paid:
        print("\nREFUSED: Pass `--allow-paid` explicitly to run S3 write, Bedrock, or Transcribe tests.")
        return 2

    if args.test_s3:
        print("\n=== S3 Round-Trip Smoke Test ===")
        s3 = S3Service(settings)
        job_id = generate_job_id("smoke")
        key = s3.build_output_key(job_id, "smoke_test.json")
        payload = {"project": "andaaz-se", "status": "ok", "job_id": job_id}
        uri = s3.upload_json(payload, key)
        downloaded = s3.download_json(uri)
        deleted = s3.delete_object(uri)
        print(json.dumps({"uploaded_uri": uri, "roundtrip_match": downloaded == payload, "deleted": deleted}, indent=2))

    if args.test_bedrock:
        print("\n=== Bedrock Smoke Test (Tiny Prompt) ===")
        from models.schemas import TranscriptResult, TranscriptSegment

        br = BedrockService(settings)
        tx = TranscriptResult(
            job_name="smoke-test",
            status="COMPLETED",
            detected_languages=["hi-IN", "en-IN"],
            full_text="Kadhai mein thoda sa ghee garam karo aur jeera daal do.",
            segments=[
                TranscriptSegment(
                    text="Kadhai mein thoda sa ghee garam karo aur jeera daal do.",
                    start_time=0.0,
                    end_time=6.0,
                    language_code="hi-IN",
                    approximate_phrases=["thoda sa"],
                )
            ],
        )
        recipe = br.generate(tx, [], recipe_id=generate_job_id("smoke"), source_video_filename="smoke.mp4")
        print(
            json.dumps(
                {
                    "recipe_name": recipe.recipe_name,
                    "ingredients": [i.name for i in recipe.ingredients],
                    "usage": br.usage.model_dump(),
                },
                indent=2,
            )
        )

    if args.test_transcribe:
        print("\n=== Amazon Transcribe Smoke Test ===")
        video_path = Path(args.test_transcribe)
        tx_svc = TranscribeService(settings)
        out = tx_svc.transcribe(video_path=video_path, job_id=generate_job_id("smoke-tx"))
        print(
            json.dumps(
                {
                    "status": out.transcript.status,
                    "detected_languages": out.transcript.detected_languages,
                    "segments": len(out.transcript.segments),
                    "preview": out.transcript.full_text[:200],
                },
                indent=2,
                ensure_ascii=False,
            )
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
