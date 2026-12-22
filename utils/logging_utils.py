"""Structured logging with automatic redaction of AWS secret-like patterns."""

from __future__ import annotations

import logging
import os
import re
from typing import Optional

_SECRET_PATTERNS = [
    re.compile(r"(AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"(?i)(aws_secret_access_key|aws_session_token|secret|token)\s*[=:]\s*['\"]?[^\s'\",]+"),
]


class SecretRedactionFilter(logging.Filter):
    """Prevents accidental leakage of credentials or tokens in log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        redacted = msg
        for pattern in _SECRET_PATTERNS:
            redacted = pattern.sub("[REDACTED]", redacted)
        if redacted != msg:
            record.msg = redacted
            record.args = ()
        return True


def get_logger(name: str, level: Optional[str] = None) -> logging.Logger:
    """Return a configured logger with secret redaction attached."""
    logger = logging.getLogger(name)
    effective_level = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    logger.setLevel(getattr(logging, effective_level, logging.INFO))

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactionFilter())
        logger.addHandler(handler)
        logger.propagate = False

    return logger
