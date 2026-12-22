"""Amazon Transcribe batch handler for Hindi + English cooking videos.

Implements `AudioProcessorInterface` so it swaps cleanly in place of
`LocalMockAudioProcessor` when AWS Cloud Mode is enabled.

Key capabilities:
- Multi-language identification (`IdentifyMultipleLanguages=True`) for `hi-IN` + `en-IN`
- Preserves word/segment timestamps and speaker labels
- Automatically flags approximate Hindi/Hinglish/English cooking cues
- Polls asynchronously with configurable timeout and interval
- Supports optional `delete_job()` cleanup after reading transcript JSON
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

from config.settings import Settings, get_settings
from models.schemas import TranscriptResult, TranscriptSegment
from processing.audio_processor import (
    AudioProbeInfo,
    AudioProcessingOutput,
    AudioProcessorInterface,
    LocalMockAudioProcessor,
)
from services.aws_session import (
    DEFAULT_BOTO_CONFIG,
    AWSConfigurationError,
    AWSServiceError,
    build_boto_session,
    format_client_error,
)
from services.s3_service import S3Service
from utils.helpers import detect_approximate_expressions, generate_job_id
from utils.logging_utils import get_logger

logger = get_logger(__name__)


def parse_transcribe_payload(
    payload: Dict[str, object],
    job_name: str,
    raw_s3_uri: Optional[str] = None,
    max_segment_seconds: float = 12.0,
) -> TranscriptResult:
    """Convert raw Amazon Transcribe JSON output into a normalized `TranscriptResult`.

    Groups word-level items into natural sentence/phrase segments while preserving
    exact start/end timestamps, detected language codes, and approximate phrases.
    """
    results = payload.get("results") if isinstance(payload, dict) else {}
    if not isinstance(results, dict):
        results = {}

    transcripts = results.get("transcripts") or []
    full_text = ""
    if isinstance(transcripts, list) and transcripts and isinstance(transcripts[0], dict):
        full_text = str(transcripts[0].get("transcript", "")).strip()

    # Collect detected languages across multi-lang / auto output formats
    detected_languages: List[str] = []
    for lang_entry in results.get("language_identification") or []:  # type: ignore[union-attr]
        if isinstance(lang_entry, dict) and lang_entry.get("code"):
            code = str(lang_entry["code"])
            if code not in detected_languages:
                detected_languages.append(code)
    if results.get("language_code"):
        lc = str(results["language_code"])
        if lc not in detected_languages:
            detected_languages.insert(0, lc)

    # Prefer Transcribe's built-in audio_segments when present; otherwise group word items
    segments: List[TranscriptSegment] = []
    audio_segments = results.get("audio_segments") or []
    if isinstance(audio_segments, list) and audio_segments:
        for seg in audio_segments:
            if not isinstance(seg, dict):
                continue
            text = str(seg.get("transcript", "")).strip()
            if not text:
                continue
            start_t = float(seg.get("start_time", 0.0) or 0.0)
            end_t = float(seg.get("end_time", start_t) or start_t)
            lang_code = seg.get("language_code")
            if lang_code and str(lang_code) not in detected_languages:
                detected_languages.append(str(lang_code))
            segments.append(
                TranscriptSegment(
                    text=text,
                    start_time=round(start_t, 2),
                    end_time=round(max(start_t, end_t), 2),
                    language_code=str(lang_code) if lang_code else (detected_languages[0] if detected_languages else None),
                    speaker_label=str(seg["speaker_label"]) if seg.get("speaker_label") else None,
                    approximate_phrases=detect_approximate_expressions(text),
                )
            )
    else:
        items = results.get("items") or []
        buf_tokens: List[str] = []
        seg_start: Optional[float] = None
        seg_end: float = 0.0
        seg_lang: Optional[str] = None
        seg_speaker: Optional[str] = None

        def _flush() -> None:
            nonlocal buf_tokens, seg_start, seg_end, seg_lang, seg_speaker
            joined = " ".join(buf_tokens).replace(" ,", ",").replace(" .", ".").replace(" ?", "?").replace(" !", "!").strip()
            if joined:
                start_v = seg_start if seg_start is not None else 0.0
                segments.append(
                    TranscriptSegment(
                        text=joined,
                        start_time=round(start_v, 2),
                        end_time=round(max(start_v, seg_end), 2),
                        language_code=seg_lang or (detected_languages[0] if detected_languages else None),
                        speaker_label=seg_speaker,
                        approximate_phrases=detect_approximate_expressions(joined),
                    )
                )
            buf_tokens = []
            seg_start = None
            seg_end = 0.0
            seg_lang = None
            seg_speaker = None

        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            item_type = item.get("type")
            alts = item.get("alternatives") or []
            token = str(alts[0].get("content", "")) if alts and isinstance(alts[0], dict) else ""
            if not token:
                continue

            if item_type == "punctuation":
                if buf_tokens:
                    buf_tokens[-1] = f"{buf_tokens[-1]}{token}"
                if token in {".", "?", "!", "।"}:
                    _flush()
                continue

            start_t = float(item.get("start_time", seg_end) or seg_end)
            end_t = float(item.get("end_time", start_t) or start_t)
            item_lang = item.get("language_code")
            item_speaker = item.get("speaker_label")

            if item_lang and str(item_lang) not in detected_languages:
                detected_languages.append(str(item_lang))

            # Split on long pause, language switch, speaker change, or max segment duration
            should_split = False
            if seg_start is not None:
                if (end_t - seg_start) >= max_segment_seconds:
                    should_split = True
                elif seg_lang and item_lang and str(item_lang) != seg_lang:
                    should_split = True
                elif seg_speaker and item_speaker and str(item_speaker) != seg_speaker:
                    should_split = True
                elif (start_t - seg_end) >= 2.0:
                    should_split = True

            if should_split:
                _flush()

            if seg_start is None:
                seg_start = start_t
            seg_end = end_t
            seg_lang = str(item_lang) if item_lang else seg_lang
            seg_speaker = str(item_speaker) if item_speaker else seg_speaker
            buf_tokens.append(token)

        _flush()

    if not full_text and segments:
        full_text = " ".join(s.text for s in segments)

    return TranscriptResult(
        job_name=job_name,
        status="COMPLETED",
        detected_languages=detected_languages,
        full_text=full_text,
        segments=segments,
        raw_transcript_s3_uri=raw_s3_uri,
        error_message=None,
    )


class TranscribeService(AudioProcessorInterface):
    """Amazon Transcribe batch client supporting Hindi/English code-switching."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        s3_service: Optional[S3Service] = None,
        session: Optional[boto3.Session] = None,
        transcribe_client=None,
    ) -> None:
        self.settings = settings or get_settings()
        self.s3_service = s3_service or S3Service(settings=self.settings, session=session)
        self._session = session
        self._client = transcribe_client

    def _ensure_configured(self) -> None:
        missing = self.settings.missing_transcribe_config()
        if missing:
            raise AWSConfigurationError(
                f"Amazon Transcribe is not configured. Missing in `.env`: {', '.join(missing)}."
            )

    def _get_client(self):
        if self._client is not None:
            return self._client
        self._ensure_configured()
        session = self._session or build_boto_session(self.settings)
        self._client = session.client(
            "transcribe",
            region_name=self.settings.aws_region,
            config=DEFAULT_BOTO_CONFIG,
        )
        return self._client

    def probe_audio(
        self,
        video_path: Path | str,
        job_id: Optional[str] = None,
        extract_wav: bool = False,
    ) -> AudioProbeInfo:
        """Reuse local ffprobe/ffmpeg inspection before uploading media to S3."""
        return LocalMockAudioProcessor().probe_audio(video_path, job_id=job_id, extract_wav=extract_wav)

    def build_job_request(
        self,
        job_name: str,
        media_s3_uri: str,
        output_key: str,
        language_options: Optional[List[str]] = None,
    ) -> Dict[str, object]:
        """Construct the StartTranscriptionJob payload according to `.env` mode."""
        mode = self.settings.transcribe_language_mode
        request: Dict[str, object] = {
            "TranscriptionJobName": job_name,
            "Media": {"MediaFileUri": media_s3_uri},
            "OutputBucketName": self.settings.s3_bucket_name,
            "OutputKey": output_key,
            "Settings": {
                "ShowSpeakerLabels": False,
                "ShowAlternatives": False,
            },
        }
        job_settings: Dict[str, object] = request["Settings"]  # type: ignore[assignment]
        if self.settings.transcribe_custom_vocabulary:
            job_settings["VocabularyName"] = self.settings.transcribe_custom_vocabulary

        langs = list(language_options or self.settings.transcribe_language_options)
        if mode == "multi" and len(langs) >= 2:
            request["IdentifyMultipleLanguages"] = True
            request["LanguageOptions"] = langs
        elif mode == "auto":
            request["IdentifyLanguage"] = True
            if langs:
                request["LanguageOptions"] = langs
        else:
            request["LanguageCode"] = langs[0] if langs else self.settings.transcribe_primary_language

        return request

    def start_and_wait(
        self,
        media_s3_uri: str,
        job_id: Optional[str] = None,
        language_options: Optional[List[str]] = None,
        progress_callback: Optional[Callable[[float, str], None]] = None,
        delete_job_after: bool = False,
    ) -> TranscriptResult:
        """Submit a batch transcription job, poll to completion, and return parsed output."""
        self._ensure_configured()
        run_id = job_id or generate_job_id("tx")
        job_name = f"andaaz-se-{run_id}"[:200]
        output_key = self.s3_service.build_output_key(run_id, f"{job_name}.json")
        client = self._get_client()

        request = self.build_job_request(
            job_name=job_name,
            media_s3_uri=media_s3_uri,
            output_key=output_key,
            language_options=language_options,
        )

        # Avoid duplicate paid job if job_name already exists
        start_needed = True
        try:
            existing = client.get_transcription_job(TranscriptionJobName=job_name)
            status = existing["TranscriptionJob"]["TranscriptionJobStatus"]
            logger.info("Reusing existing Transcribe job %s (status=%s)", job_name, status)
            start_needed = False
        except ClientError as exc:
            err_code = exc.response.get("Error", {}).get("Code", "")
            if err_code not in {"BadRequestException", "NotFoundException"}:
                raise AWSServiceError(format_client_error(exc, "Amazon Transcribe")) from exc

        if start_needed:
            if progress_callback:
                progress_callback(0.1, f"Starting Amazon Transcribe job ({self.settings.transcribe_language_mode} mode)...")
            try:
                client.start_transcription_job(**request)
                logger.info("Started Transcribe job %s for %s", job_name, media_s3_uri)
            except Exception as exc:
                raise AWSServiceError(format_client_error(exc, "Amazon Transcribe start")) from exc

        poll_interval = max(1, self.settings.transcribe_poll_interval_seconds)
        timeout_seconds = max(30, self.settings.transcribe_timeout_seconds)
        deadline = time.monotonic() + timeout_seconds

        while True:
            try:
                resp = client.get_transcription_job(TranscriptionJobName=job_name)
            except Exception as exc:
                raise AWSServiceError(format_client_error(exc, "Amazon Transcribe status")) from exc

            job_info = resp["TranscriptionJob"]
            status = str(job_info.get("TranscriptionJobStatus", "UNKNOWN"))

            if status == "COMPLETED":
                if progress_callback:
                    progress_callback(0.9, "Downloading and parsing transcript JSON from S3...")
                raw_s3_uri = f"s3://{self.settings.s3_bucket_name}/{output_key}"
                payload = self.s3_service.download_json(output_key)
                parsed = parse_transcribe_payload(payload, job_name=job_name, raw_s3_uri=raw_s3_uri)
                if delete_job_after:
                    self.delete_job(job_name)
                if progress_callback:
                    progress_callback(1.0, "Amazon Transcribe complete.")
                return parsed

            if status == "FAILED":
                reason = str(job_info.get("FailureReason", "Unknown Transcribe failure."))
                if delete_job_after:
                    self.delete_job(job_name)
                return TranscriptResult(
                    job_name=job_name,
                    status="FAILED",
                    error_message=reason,
                )

            if time.monotonic() >= deadline:
                raise AWSServiceError(
                    f"Amazon Transcribe job '{job_name}' timed out after {timeout_seconds}s (last status: {status})."
                )

            elapsed_frac = min(0.85, max(0.15, 1.0 - (deadline - time.monotonic()) / timeout_seconds))
            if progress_callback:
                progress_callback(elapsed_frac, f"Transcribing audio ({status})...")
            time.sleep(poll_interval)

    def delete_job(self, job_name: str) -> bool:
        """Delete a completed/failed Transcribe job record (best-effort)."""
        try:
            self._get_client().delete_transcription_job(TranscriptionJobName=job_name)
            logger.info("Deleted Transcribe job metadata: %s", job_name)
            return True
        except Exception as exc:
            logger.warning("Could not delete Transcribe job %s: %s", job_name, exc)
            return False

    def transcribe(
        self,
        video_path: Optional[Path | str] = None,
        duration_seconds: float = 60.0,
        language_options: Optional[List[str]] = None,
        job_id: Optional[str] = None,
        custom_transcript: Optional[str] = None,
        preset_key: Optional[str] = None,
        extract_wav: bool = False,
        media_s3_uri: Optional[str] = None,
    ) -> AudioProcessingOutput:
        """Conform to `AudioProcessorInterface` by uploading media if needed and transcribing."""
        run_id = job_id or generate_job_id("tx")
        warnings: List[str] = []

        if custom_transcript and custom_transcript.strip():
            # Respect manual transcript input without spending Transcribe credits
            local_out = LocalMockAudioProcessor().transcribe(
                video_path=video_path,
                duration_seconds=duration_seconds,
                language_options=language_options,
                job_id=run_id,
                custom_transcript=custom_transcript,
            )
            local_out.warnings.append("Skipped Amazon Transcribe API call because a custom transcript was provided.")
            return local_out

        probe = self.probe_audio(video_path, job_id=run_id, extract_wav=extract_wav) if video_path else AudioProbeInfo()

        target_uri = media_s3_uri
        if not target_uri:
            if video_path is None:
                raise ValueError("TranscribeService requires either `media_s3_uri` or `video_path`.")
            target_uri = self.s3_service.upload_video(video_path, job_id=run_id)

        transcript = self.start_and_wait(
            media_s3_uri=target_uri,
            job_id=run_id,
            language_options=language_options,
        )
        if transcript.status != "COMPLETED":
            warnings.append(transcript.error_message or "Amazon Transcribe did not complete.")

        return AudioProcessingOutput(
            transcript=transcript,
            probe_info=probe,
            is_mock_transcript=False,
            transcript_source_label=f"Amazon Transcribe ({self.settings.transcribe_language_mode} mode)",
            warnings=warnings,
        )
