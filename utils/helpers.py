"""Pure Python helpers for filenames, timestamps, IDs, and approximate phrases."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov"}

# Common Hindi / Hinglish / English approximate cooking expressions.
# Used ONLY to flag instructions that lack exact quantities or timings —
# never to convert them into fabricated measurements.
APPROXIMATE_EXPRESSION_PATTERNS = [
    r"\bthod[aei]\s*s[aei]\b",
    r"\bandaaz\s*se\b",
    r"\bandaz\s*se\b",
    r"\bswaad\s*anusaar\b",
    r"\bswad\s*anusar\b",
    r"\bhalk[aei]\s*(?:aanch|haath|brown|bhura)\b",
    r"\bdh[i]+m[ei]\s*aanch\b",
    r"\btez\s*aanch\b",
    r"\bmedium\s*flame\b",
    r"\bachh[aei]\s*se\s*(?:paka|bhun|mila)\w*\b",
    r"\bjab\s*tak\b",
    r"\bcolour\s*change\b",
    r"\bcolor\s*change\b",
    r"\bsunehra\b",
    r"\bbhura\b",
    r"\bmutthi\s*bhar\b",
    r"\bchutki\s*bhar\b",
    r"\bek\s*chutki\b",
    r"\bzar[uo]+rat\s*ke\s*hisa+b\s*se\b",
    r"\bgolden\s*brown\s*hone\s*tak\b",
    r"\bgolden\s*brown\b",
    r"\bhone\s*tak\b",
    r"\bzara\s*sa\b",
    r"\bapne\s*hisaab\s*se\b",
    r"\bto\s*taste\b",
    r"\ba\s*(?:pinch|dash|splash|handful|little\s*bit)\b",
    r"\buntil\s*(?:golden|cooked|soft|fragrant|brown|thick)\b",
    r"थोड़ा\s*सा|थोड़ी\s*सी|थोडे\s*से",
    r"अंदाज\s*से|अंदाज़\s*से",
    r"स्वाद\s*अनुसार|स्वादानुसार",
    r"धीमी\s*आंच|तेज\s*आंच",
    r"अच्छे\s*से\s*पका|जब\s*तक",
    r"चुटकी\s*भर|एक\s*चुटकी|मुट्ठी\s*भर",
    r"ज़रूरत\s*के\s*हिसाब\s*से|जरूरत\s*के\s*हिसाब\s*से",
    r"होने\s*तक",
]

_COMPILED_APPROX_PATTERNS = [
    re.compile(pattern, re.IGNORECASE | re.UNICODE)
    for pattern in APPROXIMATE_EXPRESSION_PATTERNS
]


def generate_job_id(prefix: str = "recipe") -> str:
    """Create a collision-resistant, S3/Transcribe-safe job identifier."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    short_uid = uuid.uuid4().hex[:8]
    clean_prefix = re.sub(r"[^a-zA-Z0-9-]", "", prefix).lower() or "recipe"
    return f"{clean_prefix}-{stamp}-{short_uid}"


def sanitize_filename(filename: str) -> str:
    """Sanitize uploaded filenames for safe local and S3 object keys."""
    path = Path(filename)
    ext = path.suffix.lower()
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", path.stem).strip("_")
    if not stem:
        stem = "cooking_video"
    return f"{stem[:80]}{ext}"


def is_supported_video(filename: str) -> bool:
    """Check whether a filename has a supported video extension (.mp4, .mov)."""
    return Path(filename).suffix.lower() in ALLOWED_VIDEO_EXTENSIONS


def format_timestamp(seconds: float) -> str:
    """Format seconds as MM:SS (or HH:MM:SS if >= 1 hour)."""
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def detect_approximate_expressions(text: str) -> List[str]:
    """Return unique approximate Hindi/Hinglish/English cooking phrases found in text."""
    if not text:
        return []
    matches: List[str] = []
    seen = set()
    for pattern in _COMPILED_APPROX_PATTERNS:
        for found in pattern.findall(text):
            phrase = found.strip() if isinstance(found, str) else " ".join(found).strip()
            key = phrase.lower()
            if phrase and key not in seen:
                seen.add(key)
                matches.append(phrase)
    return matches
