"""Shared backend dependencies and thread-safe atomic JobStore."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from backend.schemas import JobRecord
from config.settings import get_settings
from services.aws_pipeline import AWSPipelineOrchestrator
from services.cache_service import LocalCacheService
from services.dynamodb_service import DynamoDBService
from services.hybrid_storage import HybridCookbookStorage
from services.mock_recipe_pipeline import LocalPipelineOrchestrator
from services.storage_service import CookbookStorageService
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class JobStore:
    """Thread-safe JSON-backed job tracker surviving server reloads."""

    def __init__(self, file_path: Optional[Path] = None) -> None:
        settings = get_settings()
        self.file_path = Path(file_path) if file_path else (settings.local_data_dir / "jobs.json")
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._jobs: Dict[str, JobRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self.file_path.exists():
            return
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for item in raw:
                    try:
                        rec = JobRecord.model_validate(item)
                        self._jobs[rec.job_id] = rec
                    except Exception:
                        continue
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Could not load jobs.json: %s", exc)

    def _persist(self) -> None:
        # Keep the 30 most recent jobs to keep local JSON tiny
        ordered = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)[:30]
        payload = json.dumps([j.model_dump(mode="json") for j in ordered], indent=2, ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(dir=str(self.file_path.parent), prefix=".jobs_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            # Windows Defender / NTFS can briefly lock the target file during rapid progress updates
            last_err: Optional[Exception] = None
            for attempt in range(6):
                try:
                    os.replace(tmp_name, self.file_path)
                    return
                except PermissionError as exc:
                    last_err = exc
                    time.sleep(0.03 * (attempt + 1))
            if last_err is not None:
                # Last-resort in-place write prevents losing job completion state on Windows
                self.file_path.write_text(payload, encoding="utf-8")
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                return
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def upsert(self, record: JobRecord) -> JobRecord:
        with self._lock:
            record.updated_at = datetime.now(timezone.utc).isoformat()
            self._jobs[record.job_id] = record
            self._persist()
            return record

    def update(self, job_id: str, **fields) -> Optional[JobRecord]:
        with self._lock:
            current = self._jobs.get(job_id)
            if current is None:
                return None
            updated = current.model_copy(
                update={**fields, "updated_at": datetime.now(timezone.utc).isoformat()}
            )
            self._jobs[job_id] = updated
            self._persist()
            return updated

    def get(self, job_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(job_id)

    def list_jobs(self) -> List[JobRecord]:
        with self._lock:
            return sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)

    def count(self) -> int:
        with self._lock:
            return len(self._jobs)


_job_store: Optional[JobStore] = None


def get_job_store() -> JobStore:
    global _job_store
    if _job_store is None:
        _job_store = JobStore()
    return _job_store


def get_dynamo_service() -> DynamoDBService:
    return DynamoDBService()


def get_storage() -> HybridCookbookStorage:
    return HybridCookbookStorage(
        local_store=CookbookStorageService(),
        dynamo_service=get_dynamo_service(),
    )


def get_cache() -> LocalCacheService:
    return LocalCacheService()


def get_local_orchestrator() -> LocalPipelineOrchestrator:
    return LocalPipelineOrchestrator(storage_service=get_storage())


def get_aws_orchestrator() -> AWSPipelineOrchestrator:
    return AWSPipelineOrchestrator(storage_service=get_storage())


def to_frame_url(image_path: str) -> str:
    """Map an extracted local frame path inside `data/frames/` to a safe `/media/frames/...` URL."""
    settings = get_settings()
    try:
        rel = Path(image_path).resolve().relative_to(settings.frames_dir.resolve())
        return "/media/frames/" + rel.as_posix()
    except Exception:
        return ""
