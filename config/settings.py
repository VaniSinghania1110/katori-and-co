"""Typed environment-based settings for Andaaz Se.

No AWS credentials, bucket names, regions, or model IDs are hardcoded here.
All service-specific configuration must come from environment variables or `.env`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import dotenv_values, load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _get_str(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _get_bool(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got: {raw!r}") from exc


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be a number, got: {raw!r}") from exc


def _get_csv(name: str, default: List[str]) -> List[str]:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    """Application settings loaded strictly from environment variables."""

    # AWS core (never hardcoded)
    aws_region: str = field(default_factory=lambda: _get_str("AWS_REGION"))
    s3_bucket_name: str = field(default_factory=lambda: _get_str("S3_BUCKET_NAME"))
    s3_upload_prefix: str = field(default_factory=lambda: _get_str("S3_UPLOAD_PREFIX", "andaaz-se/videos").strip("/"))

    # Amazon Bedrock (never hardcoded)
    bedrock_model_id: str = field(default_factory=lambda: _get_str("BEDROCK_MODEL_ID"))
    bedrock_vision_model_id: str = field(default_factory=lambda: _get_str("BEDROCK_VISION_MODEL_ID"))

    # Amazon Transcribe
    transcribe_language_mode: str = field(
        default_factory=lambda: _get_str("TRANSCRIBE_LANGUAGE_MODE", "multi").lower()
    )
    transcribe_primary_language: str = field(
        default_factory=lambda: _get_str("TRANSCRIBE_PRIMARY_LANGUAGE", "hi-IN")
    )
    transcribe_language_options: List[str] = field(
        default_factory=lambda: _get_csv("TRANSCRIBE_LANGUAGE_OPTIONS", ["hi-IN", "en-IN"])
    )
    transcribe_custom_vocabulary: str = field(
        default_factory=lambda: _get_str("TRANSCRIBE_CUSTOM_VOCABULARY")
    )
    transcribe_poll_interval_seconds: int = field(
        default_factory=lambda: _get_int("TRANSCRIBE_POLL_INTERVAL_SECONDS", 5)
    )
    transcribe_timeout_seconds: int = field(
        default_factory=lambda: _get_int("TRANSCRIBE_TIMEOUT_SECONDS", 600)
    )

    # Modular OpenCV frame extraction
    enable_visual_analysis: bool = field(
        default_factory=lambda: _get_bool("ENABLE_VISUAL_ANALYSIS", True)
    )
    max_video_mb: int = field(default_factory=lambda: _get_int("MAX_VIDEO_MB", 200))
    max_extracted_frames: int = field(default_factory=lambda: _get_int("MAX_EXTRACTED_FRAMES", 10))
    frame_max_width: int = field(default_factory=lambda: _get_int("FRAME_MAX_WIDTH", 768))
    frame_jpeg_quality: int = field(default_factory=lambda: _get_int("FRAME_JPEG_QUALITY", 80))
    frame_change_threshold: float = field(
        default_factory=lambda: _get_float("FRAME_CHANGE_THRESHOLD", 0.28)
    )

    # Simple MVP local persistence
    local_data_dir: Path = field(
        default_factory=lambda: PROJECT_ROOT / _get_str("LOCAL_DATA_DIR", "data")
    )
    cookbook_file_path: Path = field(
        default_factory=lambda: PROJECT_ROOT / _get_str("COOKBOOK_FILE_PATH", "data/cookbook.json")
    )
    frames_dir: Path = field(
        default_factory=lambda: PROJECT_ROOT / _get_str("FRAMES_DIR", "data/frames")
    )

    # Logging
    log_level: str = field(default_factory=lambda: _get_str("LOG_LEVEL", "INFO").upper())

    @property
    def effective_vision_model_id(self) -> str:
        """Returns vision model override if set, otherwise primary Bedrock model ID."""
        return self.bedrock_vision_model_id or self.bedrock_model_id

    @property
    def has_explicit_aws_keys(self) -> bool:
        """True if explicit access key env vars are set (without exposing values)."""
        return bool(_get_str("AWS_ACCESS_KEY_ID") and _get_str("AWS_SECRET_ACCESS_KEY"))

    def ensure_local_dirs(self) -> None:
        """Create local runtime directories if they do not yet exist."""
        self.local_data_dir.mkdir(parents=True, exist_ok=True)
        self.frames_dir.mkdir(parents=True, exist_ok=True)
        self.cookbook_file_path.parent.mkdir(parents=True, exist_ok=True)

    def missing_s3_config(self) -> List[str]:
        missing: List[str] = []
        if not self.aws_region:
            missing.append("AWS_REGION")
        if not self.s3_bucket_name:
            missing.append("S3_BUCKET_NAME")
        return missing

    def missing_transcribe_config(self) -> List[str]:
        missing = self.missing_s3_config()
        if self.transcribe_language_mode not in {"multi", "single", "auto"}:
            missing.append("TRANSCRIBE_LANGUAGE_MODE (must be multi|single|auto)")
        if self.transcribe_language_mode == "multi" and len(self.transcribe_language_options) < 2:
            missing.append("TRANSCRIBE_LANGUAGE_OPTIONS (need at least 2 language codes for multi mode)")
        if self.transcribe_language_mode == "single" and not self.transcribe_primary_language:
            missing.append("TRANSCRIBE_PRIMARY_LANGUAGE")
        return missing

    def missing_bedrock_config(self) -> List[str]:
        missing: List[str] = []
        if not self.aws_region:
            missing.append("AWS_REGION")
        if not self.bedrock_model_id:
            missing.append("BEDROCK_MODEL_ID")
        return missing

    def config_summary(self) -> Dict[str, object]:
        """Safe, secret-free configuration status summary for UI/CLI diagnostics."""
        return {
            "aws_region_configured": bool(self.aws_region),
            "aws_region": self.aws_region or "(not set)",
            "s3_bucket_configured": bool(self.s3_bucket_name),
            "bedrock_model_configured": bool(self.bedrock_model_id),
            "bedrock_vision_model_configured": bool(self.effective_vision_model_id),
            "explicit_aws_keys_present": self.has_explicit_aws_keys,
            "transcribe_language_mode": self.transcribe_language_mode,
            "transcribe_language_options": self.transcribe_language_options,
            "visual_analysis_enabled": self.enable_visual_analysis,
            "max_extracted_frames": self.max_extracted_frames,
            "max_video_mb": self.max_video_mb,
            "missing_for_s3": self.missing_s3_config(),
            "missing_for_transcribe": self.missing_transcribe_config(),
            "missing_for_bedrock": self.missing_bedrock_config(),
        }


_cached_settings: Optional[Settings] = None


def get_settings(reload: bool = False) -> Settings:
    """Return a cached Settings instance; pass reload=True to re-read env vars.

    When reloading, only non-blank `.env` entries override existing environment
    variables so empty placeholders (e.g. `AWS_REGION=`) never clobber valid
    shell configuration.
    """
    global _cached_settings
    if _cached_settings is None or reload:
        if reload:
            env_file = PROJECT_ROOT / ".env"
            if env_file.exists():
                for key, value in dotenv_values(env_file).items():
                    if value is not None and value.strip() != "":
                        os.environ[key] = value
        _cached_settings = Settings()
    return _cached_settings
