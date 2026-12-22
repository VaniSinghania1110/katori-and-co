"""Local audio-processing interface for Andaaz Se (local MVP).

Provides a clean protocol (`AudioProcessorInterface`) so cloud speech-to-text
(Amazon Transcribe) or local models (Whisper) can drop in later without
changing the pipeline or Streamlit UI.

In local MVP mode, `LocalMockAudioProcessor`:
1. Detects whether `ffmpeg` / `ffprobe` are installed locally (optional).
2. If `ffmpeg` is available, probes audio streams and can extract a 16kHz mono
   WAV file into `data/audio/<job_id>/`.
3. Never crashes if `ffmpeg` is absent.
4. Accepts user-supplied spoken transcript text (Hindi/Hinglish/English) OR
   produces a clearly labeled mock demo transcript aligned to video duration.
5. Automatically runs `detect_approximate_expressions()` on every segment.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from config.settings import get_settings
from models.schemas import TranscriptResult, TranscriptSegment
from utils.helpers import detect_approximate_expressions, generate_job_id
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class AudioProbeInfo(BaseModel):
    """Lightweight diagnostic info about audio extraction capability & stream."""

    ffmpeg_available: bool = False
    ffprobe_available: bool = False
    has_audio_stream: Optional[bool] = None
    codec_name: Optional[str] = None
    sample_rate_hz: Optional[int] = None
    channels: Optional[int] = None
    extracted_wav_path: Optional[str] = None
    notes: List[str] = Field(default_factory=list)


class AudioProcessingOutput(BaseModel):
    """Combined output of local audio inspection + transcript generation."""

    transcript: TranscriptResult
    probe_info: AudioProbeInfo
    is_mock_transcript: bool = True
    transcript_source_label: str = "Local Mock Demo Transcript"
    warnings: List[str] = Field(default_factory=list)


class AudioProcessorInterface(ABC):
    """Abstract contract for audio inspection and speech-to-text providers."""

    @abstractmethod
    def probe_audio(self, video_path: Path | str, job_id: Optional[str] = None, extract_wav: bool = False) -> AudioProbeInfo:
        """Inspect video audio stream and optionally extract a local WAV file."""

    @abstractmethod
    def transcribe(
        self,
        video_path: Optional[Path | str] = None,
        duration_seconds: float = 60.0,
        language_options: Optional[List[str]] = None,
        job_id: Optional[str] = None,
        custom_transcript: Optional[str] = None,
        preset_key: Optional[str] = None,
        extract_wav: bool = False,
    ) -> AudioProcessingOutput:
        """Return a normalized TranscriptResult wrapped with audio diagnostics."""


# Realistic family-recipe spoken transcripts (Hinglish/Hindi/English) for local testing.
DEMO_TRANSCRIPTS: Dict[str, Dict[str, object]] = {
    "tadka_dal": {
        "title": "Dadi's Tadka Dal",
        "languages": ["hi-IN", "en-IN"],
        "lines": [
            "Arre beta, aaj hum simple ghar wali tadka dal banayenge, bilkul dadi ke style mein.",
            "Ek katori toor dal le lo aur achhe se do teen baar dho kar thoda sa paani daal do.",
            "Ab pressure cooker mein dal, chutki bhar haldi aur swaad anusaar namak daal kar dhimi aanch par pakao.",
            "Ab tadka pan mein thoda sa ghee garam karo — jab halka garam ho jaaye toh jeera daal do.",
            "Jeera tadakne lage toh kati hui pyaz daal kar jab tak colour change na ho, sunehra hone tak bhuno.",
            "Phir adrak lahsun aur ek tamatar daal do, aur thoda sa laal mirch powder andaaz se mila do.",
            "Jab masala oil chhod de, toh ubli hui dal mein tadka upar se daal kar dhak do.",
            "Aakhir mein upar se mutthi bhar hara dhaniya daal kar garma garam chawal ke saath serve karo.",
        ],
    },
    "aloo_gobi": {
        "title": "Nani's Sukhi Aloo Gobi",
        "languages": ["hi-IN", "en-IN"],
        "lines": [
            "Aaj Nani ki dry aloo gobi bana rahe hain, bina zyada paani ke.",
            "Gobhi ke florets medium cut karo aur aalu bhi barabar kaat lo.",
            "Kadhai mein thoda sa sarson ka tel tez aanch par garam karo aur dhuan aane do.",
            "Ab aalu aur gobhi daal kar medium flame par halka brown hone tak chalate raho.",
            "Uske baad chutki bhar hing, jeera, haldi aur dhaniya powder swaad anusaar daal do.",
            "Achhe se mila kar dhak do aur dhimi aanch par jab tak soft na ho tab tak pakne do.",
            "Last mein thoda sa garam masala aur kasuri methi haath se crush karke upar se chhidak do.",
        ],
    },
    "masala_chai": {
        "title": "Amma's Kadak Masala Chai",
        "languages": ["hi-IN", "en-IN"],
        "lines": [
            "Subah ki asli masala chai ke liye fresh adrak zaroor koot lena.",
            "Saucepan mein ek cup paani daal kar ubalne do, phir kooti hui adrak aur 2 elaichi daal do.",
            "Ab chai patti andaaz se daalo aur thoda sa ubalkar colour change hone do.",
            "Iske baad doodh daal do aur cheeni swaad anusaar daal kar medium flame par ubal aane do.",
            "Jab chai upar aaye toh aanch dhimi kar do aur ek do minute achhe se paka lo.",
            "Garma garam chhaan lo aur biscuit ke saath peeyo.",
        ],
    },
}


_TIMESTAMP_PREFIX_RE = re.compile(
    r"^\s*[\[\(]?(\d{1,2}):(\d{2})(?::(\d{2}))?[\]\)]?\s*[-–:]?\s*(.+)$"
)


def _parse_timestamp_seconds(match: re.Match[str]) -> float:
    first = int(match.group(1))
    second = int(match.group(2))
    third = match.group(3)
    if third is not None:
        return float(first * 3600 + second * 60 + int(third))
    return float(first * 60 + second)


def parse_user_transcript(
    raw_text: str,
    duration_seconds: float,
    default_language: str = "hi-IN",
) -> List[TranscriptSegment]:
    """Convert pasted transcript text into timestamped TranscriptSegment items.

    Supports either timestamped lines like `[00:15] Add ghee` / `01:02 - Simmer`
    or plain lines (timestamps distributed evenly across `duration_seconds`).
    """
    cleaned_lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    if not cleaned_lines:
        return []

    parsed_explicit: List[tuple[Optional[float], str]] = []
    has_explicit_ts = False
    for line in cleaned_lines:
        m = _TIMESTAMP_PREFIX_RE.match(line)
        if m:
            has_explicit_ts = True
            parsed_explicit.append((_parse_timestamp_seconds(m), m.group(4).strip()))
        else:
            parsed_explicit.append((None, line))

    safe_duration = max(float(len(cleaned_lines) * 6), float(duration_seconds or 0.0))
    step_span = safe_duration / max(1, len(cleaned_lines))

    segments: List[TranscriptSegment] = []
    for idx, (explicit_ts, text) in enumerate(parsed_explicit):
        if not text:
            continue
        if has_explicit_ts and explicit_ts is not None:
            start = explicit_ts
            next_ts = None
            if idx + 1 < len(parsed_explicit) and parsed_explicit[idx + 1][0] is not None:
                next_ts = parsed_explicit[idx + 1][0]
            end = next_ts if (next_ts is not None and next_ts > start) else start + max(4.0, step_span)
        else:
            start = round(idx * step_span, 2)
            end = round(min(safe_duration, (idx + 1) * step_span), 2)
            if end <= start:
                end = start + 5.0

        approx = detect_approximate_expressions(text)
        segments.append(
            TranscriptSegment(
                text=text,
                start_time=round(start, 2),
                end_time=round(end, 2),
                language_code=default_language,
                speaker_label="spk_0",
                approximate_phrases=approx,
            )
        )
    return segments


class LocalMockAudioProcessor(AudioProcessorInterface):
    """Local MVP audio processor with optional ffmpeg probing and mock transcripts."""

    def __init__(self, audio_output_base_dir: Optional[Path] = None) -> None:
        settings = get_settings()
        self.audio_output_base_dir = audio_output_base_dir or (settings.local_data_dir / "audio")

    def check_tools(self) -> Dict[str, Optional[str]]:
        """Return paths to ffmpeg/ffprobe if available on PATH."""
        return {
            "ffmpeg": shutil.which("ffmpeg"),
            "ffprobe": shutil.which("ffprobe"),
        }

    def probe_audio(
        self,
        video_path: Path | str,
        job_id: Optional[str] = None,
        extract_wav: bool = False,
    ) -> AudioProbeInfo:
        """Inspect a video's audio stream using ffprobe/ffmpeg if installed locally."""
        tools = self.check_tools()
        ffmpeg_bin = tools["ffmpeg"]
        ffprobe_bin = tools["ffprobe"]

        info = AudioProbeInfo(
            ffmpeg_available=bool(ffmpeg_bin),
            ffprobe_available=bool(ffprobe_bin),
        )

        path = Path(video_path)
        if not path.exists():
            info.notes.append(f"Video file not found for audio probe: {path}")
            return info

        if not ffprobe_bin:
            info.notes.append(
                "ffprobe is not installed locally; audio stream metadata cannot be inspected directly. "
                "Local mock transcript mode remains fully functional."
            )
        else:
            try:
                cmd = [
                    ffprobe_bin,
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_streams",
                    "-select_streams",
                    "a:0",
                    str(path),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
                if proc.returncode == 0 and proc.stdout.strip():
                    payload = json.loads(proc.stdout)
                    streams = payload.get("streams") or []
                    if streams:
                        stream = streams[0]
                        info.has_audio_stream = True
                        info.codec_name = stream.get("codec_name")
                        if stream.get("sample_rate"):
                            info.sample_rate_hz = int(stream["sample_rate"])
                        if stream.get("channels"):
                            info.channels = int(stream["channels"])
                        info.notes.append(
                            f"Audio stream detected ({info.codec_name or 'unknown'}, "
                            f"{info.sample_rate_hz or '?'} Hz, {info.channels or '?'} ch)."
                        )
                    else:
                        info.has_audio_stream = False
                        info.notes.append("No audio stream found in this video file.")
                else:
                    info.notes.append("ffprobe returned no audio stream information.")
            except (subprocess.SubprocessError, ValueError, OSError) as exc:
                logger.warning("ffprobe failed for %s: %s", path.name, exc)
                info.notes.append(f"Audio probe warning: {exc}")

        if extract_wav and ffmpeg_bin and info.has_audio_stream is not False:
            run_id = job_id or generate_job_id("audio")
            out_dir = self.audio_output_base_dir / run_id
            out_dir.mkdir(parents=True, exist_ok=True)
            wav_path = out_dir / "extracted_audio_16k.wav"
            try:
                cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(path),
                    "-vn",
                    "-acodec",
                    "pcm_s16le",
                    "-ar",
                    "16000",
                    "-ac",
                    "1",
                    str(wav_path),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
                if proc.returncode == 0 and wav_path.exists():
                    info.extracted_wav_path = str(wav_path.resolve())
                    info.notes.append(f"Extracted 16kHz mono WAV track to {wav_path.name}.")
                else:
                    info.notes.append("ffmpeg could not extract an audio track from this video.")
            except (subprocess.SubprocessError, OSError) as exc:
                logger.warning("ffmpeg extraction failed for %s: %s", path.name, exc)
                info.notes.append(f"WAV extraction warning: {exc}")
        elif extract_wav and not ffmpeg_bin:
            info.notes.append("Skipped WAV extraction because ffmpeg is not installed on PATH.")

        return info

    def transcribe(
        self,
        video_path: Optional[Path | str] = None,
        duration_seconds: float = 60.0,
        language_options: Optional[List[str]] = None,
        job_id: Optional[str] = None,
        custom_transcript: Optional[str] = None,
        preset_key: Optional[str] = None,
        extract_wav: bool = False,
    ) -> AudioProcessingOutput:
        """Produce a timestamped TranscriptResult from pasted text or mock demo data."""
        run_id = job_id or generate_job_id("audio")
        warnings: List[str] = []

        if video_path is not None:
            probe = self.probe_audio(video_path, job_id=run_id, extract_wav=extract_wav)
        else:
            tools = self.check_tools()
            probe = AudioProbeInfo(
                ffmpeg_available=bool(tools["ffmpeg"]),
                ffprobe_available=bool(tools["ffprobe"]),
                notes=["Demo preset mode — no uploaded video audio stream probed."],
            )

        selected_languages = list(language_options) if language_options else ["hi-IN", "en-IN"]
        primary_lang = selected_languages[0] if selected_languages else "hi-IN"

        if custom_transcript and custom_transcript.strip():
            segments = parse_user_transcript(
                custom_transcript.strip(),
                duration_seconds=duration_seconds,
                default_language=primary_lang,
            )
            full_text = " ".join(seg.text for seg in segments)
            is_mock = False
            source_label = "User-Provided Local Transcript (manual input)"
            warnings.append(
                "Using manually supplied transcript text. Cloud speech-to-text (Amazon Transcribe) is disabled in Local MVP mode."
            )
        else:
            chosen_key = preset_key if (preset_key in DEMO_TRANSCRIPTS) else "tadka_dal"
            preset = DEMO_TRANSCRIPTS[chosen_key]
            lines = list(preset["lines"])  # type: ignore[arg-type]
            preset_langs = list(preset["languages"])  # type: ignore[arg-type]
            selected_languages = preset_langs or selected_languages

            effective_duration = max(float(len(lines) * 6), float(duration_seconds or 0.0))
            span = effective_duration / max(1, len(lines))
            segments = []
            for idx, line in enumerate(lines):
                start = round(idx * span, 2)
                end = round(min(effective_duration, (idx + 1) * span), 2)
                segments.append(
                    TranscriptSegment(
                        text=line,
                        start_time=start,
                        end_time=end,
                        language_code="hi-IN" if idx % 2 == 0 else "en-IN",
                        speaker_label="spk_0",
                        approximate_phrases=detect_approximate_expressions(line),
                    )
                )
            full_text = " ".join(lines)
            is_mock = True
            source_label = f"MOCK Local Demo Transcript ({preset['title']})"
            warnings.append(
                "Mock audio transcription active: realistic Hinglish sample transcript was used instead of live speech-to-text."
            )

        transcript = TranscriptResult(
            job_name=f"local-mock-{run_id}",
            status="COMPLETED",
            detected_languages=selected_languages,
            full_text=full_text,
            segments=segments,
            raw_transcript_s3_uri=None,
            error_message=None,
        )

        logger.info(
            "Local audio processing complete for %s (%d segments, mock=%s)",
            run_id,
            len(segments),
            is_mock,
        )

        return AudioProcessingOutput(
            transcript=transcript,
            probe_info=probe,
            is_mock_transcript=is_mock,
            transcript_source_label=source_label,
            warnings=warnings,
        )
