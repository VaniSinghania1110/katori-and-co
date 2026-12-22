"""Amazon S3 service handler for Andaaz Se.

Handles cooking video uploads, organized S3 key prefixes, transcript & recipe
JSON storage, existence checks (to avoid duplicate uploads), read-only bucket
verification, and cleanup of temporary objects.

IMPORTANT: This module NEVER creates or deletes S3 buckets automatically.
"""

from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

import boto3
from botocore.exceptions import ClientError

from config.settings import Settings, get_settings
from services.aws_session import (
    DEFAULT_BOTO_CONFIG,
    AWSConfigurationError,
    AWSServiceError,
    build_boto_session,
    format_client_error,
)
from utils.helpers import is_supported_video, sanitize_filename
from utils.logging_utils import get_logger

logger = get_logger(__name__)


def parse_s3_uri(s3_uri: str) -> Tuple[str, str]:
    """Split `s3://bucket/key/path` into `(bucket, key)`."""
    parsed = urlparse(s3_uri)
    if parsed.scheme != "s3" or not parsed.netloc or not parsed.path.lstrip("/"):
        raise ValueError(f"Invalid S3 URI: {s3_uri!r}")
    return parsed.netloc, parsed.path.lstrip("/")


class S3Service:
    """Secure, least-privilege wrapper around Amazon S3 operations."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        session: Optional[boto3.Session] = None,
        s3_client=None,
    ) -> None:
        self.settings = settings or get_settings()
        self._session = session
        self._client = s3_client

    @property
    def bucket_name(self) -> str:
        return self.settings.s3_bucket_name.strip()

    @property
    def region(self) -> str:
        return self.settings.aws_region.strip()

    def _ensure_configured(self) -> None:
        missing = self.settings.missing_s3_config()
        if missing:
            raise AWSConfigurationError(
                f"S3 is not configured. Missing in `.env`: {', '.join(missing)}. "
                "Create a private S3 bucket manually in ap-south-1 and update `.env`."
            )

    def _get_client(self):
        if self._client is not None:
            return self._client
        self._ensure_configured()
        session = self._session or build_boto_session(self.settings)
        self._client = session.client("s3", region_name=self.region, config=DEFAULT_BOTO_CONFIG)
        return self._client

    def build_video_key(self, job_id: str, filename: str) -> str:
        """Build an organized object key: `<prefix>/<job_id>/source/<safe_name>`."""
        prefix = self.settings.s3_upload_prefix.strip("/") or "andaaz-se/videos"
        safe_name = sanitize_filename(filename)
        return f"{prefix}/{job_id}/source/{safe_name}"

    def build_output_key(self, job_id: str, artifact_name: str) -> str:
        """Build an organized output key: `<prefix>/<job_id>/outputs/<artifact_name>`."""
        prefix = self.settings.s3_upload_prefix.strip("/") or "andaaz-se/videos"
        safe_artifact = sanitize_filename(artifact_name)
        return f"{prefix}/{job_id}/outputs/{safe_artifact}"

    def build_frame_key(self, job_id: str, frame_filename: str) -> str:
        """Build an organized frame key: `<prefix>/<job_id>/frames/<frame_filename>`."""
        prefix = self.settings.s3_upload_prefix.strip("/") or "andaaz-se/videos"
        safe_name = sanitize_filename(frame_filename)
        return f"{prefix}/{job_id}/frames/{safe_name}"

    def upload_frame(self, local_frame_path: Path | str, job_id: str) -> str:
        """Upload an extracted OpenCV JPEG keyframe privately to S3 and return its `s3://` URI."""
        path = Path(local_frame_path)
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Frame image not found: {path}")
        key = self.build_frame_key(job_id, path.name)
        client = self._get_client()
        try:
            client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=path.read_bytes(),
                ContentType="image/jpeg",
                ServerSideEncryption="AES256",
            )
            s3_uri = f"s3://{self.bucket_name}/{key}"
            logger.info("Uploaded keyframe %s to %s", path.name, s3_uri)
            return s3_uri
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon S3 frame upload")) from exc

    def check_bucket_access(self) -> Dict[str, object]:
        """Verify bucket exists and is accessible using read-only `head_bucket`."""
        self._ensure_configured()
        client = self._get_client()
        try:
            client.head_bucket(Bucket=self.bucket_name)
            return {
                "ok": True,
                "bucket": self.bucket_name,
                "region": self.region,
                "message": f"Bucket '{self.bucket_name}' is reachable in '{self.region}'.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "bucket": self.bucket_name,
                "region": self.region,
                "message": format_client_error(exc, "Amazon S3"),
            }

    def object_exists(self, key: str) -> bool:
        """Return True if an object key already exists in the configured bucket."""
        client = self._get_client()
        try:
            client.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise AWSServiceError(format_client_error(exc, "Amazon S3")) from exc

    def upload_video(
        self,
        local_path: Path | str,
        job_id: str,
        original_filename: Optional[str] = None,
        skip_if_exists: bool = True,
    ) -> str:
        """Upload an MP4/MOV cooking video privately (AES256 SSE) and return its `s3://` URI."""
        path = Path(local_path)
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Video file not found: {path}")

        display_name = original_filename or path.name
        if not is_supported_video(display_name):
            raise ValueError(f"Unsupported video format '{path.suffix}'. Allowed: MP4, MOV.")

        size_mb = path.stat().st_size / (1024.0 * 1024.0)
        if size_mb > self.settings.max_video_mb:
            raise ValueError(
                f"Video size ({size_mb:.1f} MB) exceeds configured MAX_VIDEO_MB ({self.settings.max_video_mb} MB)."
            )

        key = self.build_video_key(job_id, display_name)
        s3_uri = f"s3://{self.bucket_name}/{key}"

        if skip_if_exists and self.object_exists(key):
            logger.info("Skipping duplicate S3 upload; object already exists at %s", s3_uri)
            return s3_uri

        content_type, _ = mimetypes.guess_type(display_name)
        extra_args = {
            "ServerSideEncryption": "AES256",
            "ContentType": content_type or "video/mp4",
        }

        client = self._get_client()
        try:
            client.upload_file(str(path), self.bucket_name, key, ExtraArgs=extra_args)
            logger.info("Uploaded cooking video (%.2f MB) to %s", size_mb, s3_uri)
            return s3_uri
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon S3 upload")) from exc

    def upload_json(self, payload: dict, key: str) -> str:
        """Upload a JSON analysis artifact with AES256 encryption and return its `s3://` URI."""
        client = self._get_client()
        body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        try:
            client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=body,
                ContentType="application/json; charset=utf-8",
                ServerSideEncryption="AES256",
            )
            s3_uri = f"s3://{self.bucket_name}/{key}"
            logger.info("Stored JSON artifact at %s (%d bytes)", s3_uri, len(body))
            return s3_uri
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon S3 JSON upload")) from exc

    def download_json(self, s3_uri_or_key: str) -> dict:
        """Download and parse a JSON object from either an `s3://` URI or object key."""
        if s3_uri_or_key.startswith("s3://"):
            bucket, key = parse_s3_uri(s3_uri_or_key)
        else:
            self._ensure_configured()
            bucket, key = self.bucket_name, s3_uri_or_key.lstrip("/")

        client = self._get_client()
        try:
            response = client.get_object(Bucket=bucket, Key=key)
            raw = response["Body"].read().decode("utf-8")
            return json.loads(raw)
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon S3 JSON download")) from exc

    def list_job_objects(self, job_id: str) -> List[str]:
        """List object keys stored under `<prefix>/<job_id>/`."""
        prefix = f"{self.settings.s3_upload_prefix.strip('/') or 'andaaz-se/videos'}/{job_id}/"
        client = self._get_client()
        try:
            resp = client.list_objects_v2(Bucket=self.bucket_name, Prefix=prefix)
            return [obj["Key"] for obj in resp.get("Contents", [])]
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon S3 list")) from exc

    def delete_object(self, s3_uri_or_key: str) -> bool:
        """Delete a single temporary object (e.g., after processing to keep storage cost near zero)."""
        if s3_uri_or_key.startswith("s3://"):
            bucket, key = parse_s3_uri(s3_uri_or_key)
        else:
            self._ensure_configured()
            bucket, key = self.bucket_name, s3_uri_or_key.lstrip("/")

        client = self._get_client()
        try:
            client.delete_object(Bucket=bucket, Key=key)
            logger.info("Deleted temporary S3 object s3://%s/%s", bucket, key)
            return True
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon S3 delete")) from exc

    def cleanup_job_videos(self, job_id: str) -> int:
        """Delete uploaded source video(s) for a job while keeping compact JSON outputs."""
        keys = self.list_job_objects(job_id)
        video_keys = [k for k in keys if "/source/" in k]
        deleted = 0
        for key in video_keys:
            if self.delete_object(key):
                deleted += 1
        return deleted
