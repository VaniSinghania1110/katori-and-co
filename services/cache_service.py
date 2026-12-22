"""Persistent local JSON cache to avoid duplicate AWS API calls and save credits.

Keys are SHA-256 digests of model IDs, prompt payloads, or image bytes.
Cached artifacts stay strictly local inside `data/cache/` (gitignored).
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Optional

from config.settings import get_settings
from utils.logging_utils import get_logger

logger = get_logger(__name__)


def make_cache_key(namespace: str, *parts: str | bytes) -> str:
    """Compute a deterministic SHA-256 cache key."""
    hasher = hashlib.sha256()
    hasher.update(namespace.encode("utf-8"))
    hasher.update(b"::")
    for part in parts:
        if isinstance(part, bytes):
            hasher.update(part)
        else:
            hasher.update(str(part).encode("utf-8"))
        hasher.update(b"|")
    return hasher.hexdigest()


class LocalCacheService:
    """Atomic file-backed JSON cache protecting the $25 AWS credit budget."""

    def __init__(self, cache_dir: Optional[Path] = None, enabled: bool = True) -> None:
        settings = get_settings()
        self.cache_dir = Path(cache_dir) if cache_dir else (settings.local_data_dir / "cache")
        self.enabled = enabled
        if self.enabled:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        safe = "".join(c for c in key if c.isalnum())[:64] or "entry"
        return self.cache_dir / f"{safe}.json"

    def get(self, key: str) -> Optional[dict]:
        if not self.enabled:
            return None
        path = self._path_for(key)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
            return None
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Ignoring corrupt cache entry %s: %s", path.name, exc)
            return None

    def set(self, key: str, value: dict) -> None:
        if not self.enabled:
            return
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        target = self._path_for(key)
        payload = json.dumps(value, indent=2, ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(dir=str(self.cache_dir), prefix=".cache_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            os.replace(tmp_name, target)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def stats(self) -> dict:
        if not self.cache_dir.exists():
            return {"entries": 0, "size_kb": 0.0, "path": str(self.cache_dir)}
        files = [p for p in self.cache_dir.glob("*.json") if p.is_file()]
        total_bytes = sum(p.stat().st_size for p in files)
        return {
            "entries": len(files),
            "size_kb": round(total_bytes / 1024.0, 1),
            "path": str(self.cache_dir),
        }

    def clear(self) -> int:
        if not self.cache_dir.exists():
            return 0
        removed = 0
        for path in self.cache_dir.glob("*.json"):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
        return removed
