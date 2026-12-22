"""Shared Boto3 session factory, config validation, and STS health checks.

Strictly reads region and credentials from environment variables or standard
AWS credential providers (`aws configure` / IAM role / SSO). Never hardcodes
keys, bucket names, regions, or model IDs, and never creates AWS resources.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional

import boto3
from botocore.config import Config
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    PartialCredentialsError,
    ProfileNotFound,
)
from pydantic import BaseModel, Field

from config.settings import Settings, get_settings
from utils.logging_utils import get_logger

logger = get_logger(__name__)

# Conservative HTTP config to avoid hanging Streamlit or leaking retries.
DEFAULT_BOTO_CONFIG = Config(
    connect_timeout=10,
    read_timeout=90,
    retries={"max_attempts": 3, "mode": "standard"},
)


class AWSConfigurationError(RuntimeError):
    """Raised when required AWS env vars or credentials are missing."""


class AWSServiceError(RuntimeError):
    """Raised when an AWS API call fails with a user-actionable message."""


class AWSConnectionReport(BaseModel):
    """Secret-free result of checking local AWS config & STS identity."""

    config_ready: bool = False
    credentials_found: bool = False
    authenticated: bool = False
    region: str = "(not set)"
    account_id_masked: Optional[str] = None
    arn: Optional[str] = None
    missing_for_s3: List[str] = Field(default_factory=list)
    missing_for_transcribe: List[str] = Field(default_factory=list)
    missing_for_bedrock: List[str] = Field(default_factory=list)
    message: str = ""
    details: Dict[str, object] = Field(default_factory=dict)


def _mask_account_id(account_id: str) -> str:
    if len(account_id) <= 4:
        return "****"
    return f"********{account_id[-4:]}"


def format_client_error(exc: Exception, service_name: str) -> str:
    """Turn botocore exceptions into clear, secret-free diagnostic messages."""
    if isinstance(exc, (NoCredentialsError, PartialCredentialsError)):
        return (
            f"{service_name}: AWS credentials not found or incomplete. "
            "Run `aws configure --profile andaaz-se` (or set AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY in `.env`) "
            "once your AWS account is activated."
        )
    if isinstance(exc, ClientError):
        err = exc.response.get("Error", {})
        code = err.get("Code", "ClientError")
        msg = err.get("Message", str(exc))
        hints = {
            "AccessDenied": "Check that your IAM user/role has least-privilege permissions for this action.",
            "AccessDeniedException": "Verify IAM permissions and ensure Bedrock Model Access is enabled in this region.",
            "UnrecognizedClientException": "Your AWS access key appears invalid or the account is not yet activated.",
            "InvalidClientTokenId": "The configured AWS credentials are invalid or expired.",
            "ExpiredToken": "Temporary AWS credentials have expired; refresh your session token or SSO login.",
            "NoSuchBucket": "The configured S3 bucket does not exist in this account/region. Create it manually first.",
            "OptInRequired": "Your AWS account is not yet opted into this service or region.",
            "ResourceNotFoundException": "Check that the model ID / inference profile exists in the configured AWS region.",
            "ValidationException": "Verify the model ID or request parameters match the selected region.",
            "ThrottlingException": "Rate limit reached; retry in a moment.",
        }
        hint = hints.get(code, "")
        return f"{service_name} error ({code}): {msg}" + (f" Hint: {hint}" if hint else "")
    if isinstance(exc, BotoCoreError):
        return f"{service_name} connection error: {exc}"
    return f"{service_name} error: {exc}"


def build_boto_session(
    settings: Optional[Settings] = None,
    region_override: Optional[str] = None,
    profile_name: Optional[str] = None,
) -> boto3.Session:
    """Create a Boto3 session using standard credential chain + `.env` settings.

    Note: Calling this does NOT make any network request or incur any charges.
    """
    cfg = settings or get_settings()
    region = (region_override or cfg.aws_region or os.getenv("AWS_DEFAULT_REGION", "")).strip() or None
    profile = (profile_name or os.getenv("AWS_PROFILE", "")).strip() or None

    # Allow explicit profile only when explicit env keys aren't supplied
    if cfg.has_explicit_aws_keys:
        session = boto3.Session(
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "").strip() or None,
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "").strip() or None,
            aws_session_token=os.getenv("AWS_SESSION_TOKEN", "").strip() or None,
            region_name=region,
        )
    elif profile:
        session = boto3.Session(profile_name=profile, region_name=region)
    else:
        session = boto3.Session(region_name=region)
    return session


def require_aws_region(settings: Optional[Settings] = None) -> str:
    """Ensure AWS_REGION is set before making live AWS calls."""
    cfg = settings or get_settings()
    region = cfg.aws_region.strip()
    if not region:
        raise AWSConfigurationError(
            "AWS_REGION is not set. Add `AWS_REGION=ap-south-1` (Mumbai) to your `.env` file "
            "before enabling AWS Cloud Mode."
        )
    return region


def inspect_local_aws_config(settings: Optional[Settings] = None) -> AWSConnectionReport:
    """Check local config and credential chain WITHOUT making any network calls."""
    cfg = settings or get_settings()
    missing_s3 = cfg.missing_s3_config()
    missing_tx = cfg.missing_transcribe_config()
    missing_br = cfg.missing_bedrock_config()

    profile_error: Optional[str] = None
    has_creds = False
    try:
        session = build_boto_session(cfg)
        has_creds = session.get_credentials() is not None
    except ProfileNotFound as exc:
        profile_error = f"AWS CLI profile not configured yet: {exc}"

    config_ready = not (missing_s3 or missing_tx or missing_br)

    if profile_error:
        msg = f"{profile_error} Run `aws configure --profile andaaz-se` after activating your AWS account."
    elif not config_ready:
        msg = "AWS configuration is incomplete. Local Mock Mode remains safe and active."
    elif not has_creds:
        msg = "Environment variables are set, but no AWS credentials were found in the local credential chain."
    else:
        msg = "Local config and credential provider detected. Click 'Verify STS Identity' to test live auth."

    return AWSConnectionReport(
        config_ready=config_ready,
        credentials_found=has_creds,
        authenticated=False,
        region=cfg.aws_region or "(not set)",
        missing_for_s3=missing_s3,
        missing_for_transcribe=missing_tx,
        missing_for_bedrock=missing_br,
        message=msg,
        details={
            "s3_bucket_configured": bool(cfg.s3_bucket_name),
            "bedrock_model_configured": bool(cfg.bedrock_model_id),
            "bedrock_vision_model_configured": bool(cfg.effective_vision_model_id),
            "explicit_aws_keys_present": cfg.has_explicit_aws_keys,
            "aws_profile_present": bool(os.getenv("AWS_PROFILE", "").strip()),
        },
    )


def verify_sts_identity(
    settings: Optional[Settings] = None,
    session: Optional[boto3.Session] = None,
) -> AWSConnectionReport:
    """Verify AWS credentials with a free read-only `sts:GetCallerIdentity` call.

    Only invoke when the user explicitly clicks a verification button or runs
    `scripts/test_aws.py`.
    """
    cfg = settings or get_settings()
    report = inspect_local_aws_config(cfg)

    if not cfg.aws_region:
        report.message = "Cannot verify STS: AWS_REGION is not configured in `.env`."
        return report
    if not report.credentials_found and session is None:
        report.message = (
            "No AWS credentials found locally. Configure IAM credentials via `aws configure --profile andaaz-se` "
            "or `.env` once your AWS account is activated."
        )
        return report

    active_session = session or build_boto_session(cfg)
    try:
        sts = active_session.client("sts", region_name=cfg.aws_region, config=DEFAULT_BOTO_CONFIG)
        identity = sts.get_caller_identity()
        account_id = str(identity.get("Account", ""))
        arn = str(identity.get("Arn", ""))
        report.credentials_found = True
        report.authenticated = True
        report.account_id_masked = _mask_account_id(account_id)
        report.arn = arn
        report.message = f"AWS authentication verified in region '{cfg.aws_region}'."
        logger.info("STS identity verified for %s in %s", report.account_id_masked, cfg.aws_region)
        return report
    except Exception as exc:
        report.authenticated = False
        report.message = format_client_error(exc, "AWS STS")
        logger.warning("STS verification failed: %s", report.message)
        return report
