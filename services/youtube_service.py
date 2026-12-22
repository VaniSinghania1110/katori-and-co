"""YouTube caption/transcript fetcher for Andaaz Se (zero API key, honest errors).

Uses ``youtube-transcript-api`` (v1.x) to fetch real timestamped captions from a
public YouTube cooking video URL and groups tiny subtitle fragments into natural,
cooking-step-sized segments with ``[MM:SS]`` timestamps.

Never fabricates transcripts when captions are disabled or unreachable.
"""

from __future__ import annotations

import json
import re
from typing import List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field

from utils.helpers import format_timestamp
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class YouTubeTranscriptError(RuntimeError):
    """Raised when a YouTube URL is invalid or real captions cannot be fetched."""


class YouTubeFetchResult(BaseModel):
    """Structured real YouTube caption extraction result."""

    video_id: str
    url: str
    title: Optional[str] = None
    language_code: str = "en"
    is_generated: bool = False
    formatted_transcript: str
    segment_count: int = 0
    duration_seconds: float = 60.0
    warnings: List[str] = Field(default_factory=list)


_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def extract_youtube_video_id(url: str) -> str:
    """Parse an 11-character YouTube video ID from standard, short, or Shorts URLs."""
    raw = (url or "").strip()
    if not raw:
        raise YouTubeTranscriptError("Please paste a valid YouTube cooking video link.")

    if _YT_ID_RE.match(raw):
        return raw

    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"

    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")

    video_id: Optional[str] = None
    if host == "youtu.be":
        video_id = parsed.path.lstrip("/").split("/")[0]
    elif host in {"youtube.com", "youtube-nocookie.com"}:
        if parsed.path == "/watch":
            video_id = (parse_qs(parsed.query).get("v") or [None])[0]
        else:
            for prefix in ("/shorts/", "/embed/", "/live/", "/v/"):
                if parsed.path.startswith(prefix):
                    video_id = parsed.path[len(prefix) :].split("/")[0]
                    break

    if not video_id or not _YT_ID_RE.match(video_id):
        raise YouTubeTranscriptError(
            "Could not recognize that YouTube link. Please paste a full watch URL, youtu.be link, or Shorts URL."
        )
    return video_id


def fetch_youtube_title(video_id: str, timeout: float = 5.0) -> Optional[str]:
    """Fetch public video title via YouTube oEmbed (no API key required)."""
    watch_url = f"https://www.youtube.com/watch?v={video_id}"
    oembed_url = f"https://www.youtube.com/oembed?url={quote(watch_url, safe='')}&format=json"
    try:
        req = Request(oembed_url, headers={"User-Agent": "AndaazSe/2.0"})
        with urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
            title = str(payload.get("title") or "").strip()
            return title or None
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        logger.debug("YouTube oEmbed title lookup skipped for %s: %s", video_id, exc)
        return None


def _group_snippets_into_steps(
    snippets: List[dict],
    target_window_seconds: float = 18.0,
    max_steps: int = 18,
) -> List[tuple[float, str]]:
    """Merge rapid subtitle fragments into clean cooking-step chunks."""
    cleaned: List[tuple[float, str]] = []
    for item in snippets:
        txt = re.sub(r"\s+", " ", str(item.get("text") or "")).strip()
        # Strip bracketed music/sound cues like [Music]
        txt = re.sub(r"^\[(?:music|applause|laughter|संगीत)\]$", "", txt, flags=re.IGNORECASE).strip()
        if not txt:
            continue
        start = float(item.get("start") or 0.0)
        cleaned.append((start, txt))

    if not cleaned:
        return []

    total_duration = max(1.0, cleaned[-1][0] + 4.0)
    # Dynamically widen window for longer videos so steps stay readable (typically 5–16 steps)
    dynamic_window = max(target_window_seconds, total_duration / max_steps)

    grouped: List[tuple[float, str]] = []
    chunk_start = cleaned[0][0]
    buf: List[str] = []

    for start, txt in cleaned:
        buf.append(txt)
        joined = " ".join(buf)
        ends_sentence = txt.endswith((".", "!", "?", "।"))
        elapsed = start - chunk_start
        if (elapsed >= dynamic_window and ends_sentence) or elapsed >= dynamic_window * 1.45 or len(joined) >= 220:
            grouped.append((chunk_start, joined))
            buf = []
            chunk_start = start

    if buf:
        grouped.append((chunk_start, " ".join(buf)))

    return grouped


def _language_priority(preferred_language: str) -> List[str]:
    pref = (preferred_language or "hinglish").lower()
    if pref.startswith("hi"):
        return ["hi", "hi-IN", "en-IN", "en"]
    if pref.startswith("en"):
        return ["en-IN", "en", "en-US", "en-GB", "hi", "hi-IN"]
    # Hinglish / auto: prefer Hindi or Indian English first
    return ["hi", "hi-IN", "en-IN", "en"]


def fetch_youtube_transcript(
    url: str,
    preferred_language: str = "hinglish",
) -> YouTubeFetchResult:
    """Fetch real timestamped captions from a YouTube cooking video URL."""
    video_id = extract_youtube_video_id(url)
    canonical_url = f"https://www.youtube.com/watch?v={video_id}"

    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError as exc:
        raise YouTubeTranscriptError(
            "YouTube caption reader (`youtube-transcript-api`) is not installed on the server."
        ) from exc

    lang_order = _language_priority(preferred_language)
    warnings: List[str] = []

    try:
        api = YouTubeTranscriptApi()
        transcript_list = api.list(video_id)

        chosen = None
        for code in lang_order:
            try:
                chosen = transcript_list.find_manually_created_transcript([code])
                break
            except Exception:
                continue
        if chosen is None:
            for code in lang_order:
                try:
                    chosen = transcript_list.find_generated_transcript([code])
                    break
                except Exception:
                    continue
        if chosen is None:
            # Fall back to the first available caption track
            for track in transcript_list:
                chosen = track
                break

        if chosen is None:
            raise YouTubeTranscriptError(
                "No captions/subtitles were found on this YouTube video. Try uploading the MP4 or pasting the spoken steps directly."
            )

        raw_fetched = chosen.fetch()
        snippets = [
            {
                "text": getattr(s, "text", s["text"] if isinstance(s, dict) else ""),
                "start": float(getattr(s, "start", s["start"] if isinstance(s, dict) else 0.0)),
                "duration": float(getattr(s, "duration", s["duration"] if isinstance(s, dict) else 0.0)),
            }
            for s in raw_fetched
        ]
        lang_code = getattr(chosen, "language_code", "en")
        is_generated = bool(getattr(chosen, "is_generated", False))
    except YouTubeTranscriptError:
        raise
    except Exception as exc:
        logger.warning("YouTube transcript fetch failed for %s: %s", video_id, exc)
        raise YouTubeTranscriptError(
            "Could not fetch captions from this YouTube video (captions may be disabled, private, or blocked). "
            "You can paste the recipe transcript or upload an MP4 video instead."
        ) from exc

    grouped = _group_snippets_into_steps(snippets)
    if not grouped:
        raise YouTubeTranscriptError(
            "This YouTube video returned empty captions. Please paste the spoken steps or upload an MP4 video."
        )

    duration = max(15.0, max((float(s["start"]) + float(s["duration"]) for s in snippets), default=60.0))
    formatted_lines = [f"[{format_timestamp(ts)}] {text}" for ts, text in grouped]

    if is_generated:
        warnings.append(
            f"Fetched auto-generated YouTube captions ({lang_code}); minor speech-to-text typos may appear."
        )
    else:
        warnings.append(f"Fetched YouTube captions ({lang_code}) directly from the provided video link.")

    title = fetch_youtube_title(video_id)

    return YouTubeFetchResult(
        video_id=video_id,
        url=canonical_url,
        title=title,
        language_code=lang_code,
        is_generated=is_generated,
        formatted_transcript="\n".join(formatted_lines),
        segment_count=len(grouped),
        duration_seconds=round(duration, 1),
        warnings=warnings,
    )
