"""End-to-end AWS Cloud Mode pipeline orchestrator for Andaaz Se.

Pipeline stages (all guarded by explicit config & credential checks):
1. Preflight check (region, bucket, model ID, credentials)
2. Local modular OpenCV keyframe extraction
3. Private S3 upload of cooking video (AES256, duplicate-skip)
4. Amazon Transcribe batch job (hi-IN + en-IN) — skipped if user pastes transcript
5. Optional Amazon Bedrock multimodal vision analysis on extracted keyframes
6. Grounded recipe synthesis via Strands Agents (or direct Bedrock Converse)
7. Store final recipe JSON to S3 (+ optional temp video cleanup) & local cookbook

NOTE: This module NEVER creates S3 buckets, IAM roles, or persistent resources.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Callable, List, Optional

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from agents.andaaz_agent import AndaazAgentOrchestrator
from config.settings import Settings, get_settings
from models.schemas import AnalysisJob, FrameObservation, TranscriptResult
from processing.audio_processor import (
    AudioProbeInfo,
    AudioProcessingOutput,
    LocalMockAudioProcessor,
    parse_user_transcript,
)
from processing.video_processor import FrameExtractionConfig, VideoExtractionResult, VideoProcessor
from services.aws_session import AWSConfigurationError, inspect_local_aws_config
from services.bedrock_service import BedrockService, BedrockUsageStats
from services.mock_recipe_pipeline import LocalPipelineResult
from services.s3_service import S3Service
from services.storage_service import CookbookStorageService
from services.transcribe_service import TranscribeService
from utils.helpers import generate_job_id, sanitize_filename
from utils.logging_utils import get_logger

logger = get_logger(__name__)


_TRANSCRIBE_UNAVAILABLE_MARKERS = (
    "subscriptionrequiredexception",
    "account is currently being verified",
    "optinrequired",
    "accessdenied",
    "accessdeniedexception",
    "unrecognizedclientexception",
)


def _is_transcribe_unavailable_error(reason: str) -> bool:
    lower = (reason or "").lower()
    return any(marker in lower for marker in _TRANSCRIBE_UNAVAILABLE_MARKERS)


class TranscriptionUnavailableError(RuntimeError):
    """Raised when Amazon Transcribe cannot run (e.g., pending subscription/verification).

    Carries the safely stored S3 video URI and extracted OpenCV frames so the job
    can pause cleanly in `PENDING_TRANSCRIPT` and resume later with a manual
    Hindi, English, or Hinglish transcript — never substituting fake text.
    """

    def __init__(
        self,
        reason: str,
        source_video_s3_uri: Optional[str],
        video_result: Optional[VideoExtractionResult],
        duration_seconds: float,
        transcription_status: str = "UNAVAILABLE",
        warnings: Optional[List[str]] = None,
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.source_video_s3_uri = source_video_s3_uri
        self.video_result = video_result
        self.duration_seconds = duration_seconds
        self.transcription_status = transcription_status
        self.warnings = list(warnings or [])


class AWSPipelineResult(LocalPipelineResult):
    """Extends LocalPipelineResult with AWS artifact URIs and Bedrock cost metrics."""

    source_video_s3_uri: Optional[str] = None
    recipe_output_s3_uri: Optional[str] = None
    temp_video_deleted: bool = False
    orchestration_engine: str = "strands_agent"
    transcription_status: str = "COMPLETED"
    transcript_origin: str = "aws_transcribe"
    bedrock_usage: Optional[BedrockUsageStats] = None
    aws_notes: List[str] = Field(default_factory=list)


class AWSPipelineOrchestrator:
    """Coordinates S3, OpenCV, Transcribe, Bedrock, and Strands Agents."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        video_processor: Optional[VideoProcessor] = None,
        s3_service: Optional[S3Service] = None,
        transcribe_service: Optional[TranscribeService] = None,
        bedrock_service: Optional[BedrockService] = None,
        agent_orchestrator: Optional["AndaazAgentOrchestrator"] = None,
        storage_service: Optional[CookbookStorageService] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_local_dirs()
        self.uploads_dir = self.settings.local_data_dir / "uploads"
        self.uploads_dir.mkdir(parents=True, exist_ok=True)

        self.video_processor = video_processor or VideoProcessor()
        self.s3_service = s3_service or S3Service(settings=self.settings)
        self.transcribe_service = transcribe_service or TranscribeService(
            settings=self.settings, s3_service=self.s3_service
        )
        self.bedrock_service = bedrock_service or BedrockService(settings=self.settings)
        if agent_orchestrator is None:
            from agents.andaaz_agent import AndaazAgentOrchestrator as _AgentOrch

            agent_orchestrator = _AgentOrch(settings=self.settings)
        self.agent_orchestrator = agent_orchestrator
        self.storage_service = storage_service or CookbookStorageService()

    def preflight(self, require_video_services: bool = True) -> None:
        """Fail fast with clear guidance before uploading anything or incurring costs."""
        report = inspect_local_aws_config(self.settings)
        missing: List[str] = []
        if require_video_services:
            missing.extend(report.missing_for_s3)
            for item in report.missing_for_transcribe:
                if item not in missing:
                    missing.append(item)
        for item in report.missing_for_bedrock:
            if item not in missing:
                missing.append(item)

        if missing:
            raise AWSConfigurationError(
                f"AWS Cloud Mode is missing required `.env` settings: {', '.join(missing)}. "
                "See AWS_SETUP.md or switch back to Local Mock Mode."
            )
        if not report.credentials_found:
            raise AWSConfigurationError(
                "No AWS credentials found locally. Activate your account, configure IAM credentials "
                "(`aws configure --profile andaaz-se`), or switch back to Local Mock Mode."
            )

    def save_uploaded_video(self, filename: str, file_bytes: bytes, job_id: str) -> Path:
        safe_name = sanitize_filename(filename)
        run_dir = self.uploads_dir / job_id
        run_dir.mkdir(parents=True, exist_ok=True)
        target = run_dir / safe_name
        target.write_bytes(file_bytes)
        return target

    def run(
        self,
        video_path: Optional[Path | str] = None,
        video_filename: Optional[str] = None,
        enable_visual_analysis: bool = True,
        enable_bedrock_vision: bool = True,
        use_strands_agent: bool = True,
        frame_config: Optional[FrameExtractionConfig] = None,
        custom_transcript: Optional[str] = None,
        custom_recipe_name: Optional[str] = None,
        language_options: Optional[List[str]] = None,
        auto_save_local: bool = True,
        upload_outputs_to_s3: bool = True,
        delete_temp_video_after: bool = False,
        delete_transcribe_job_after: bool = False,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> AWSPipelineResult:
        """Execute full AWS Cloud Mode workflow with strict cost/safety guards."""
        has_manual_tx = bool(custom_transcript and custom_transcript.strip())
        self.preflight(require_video_services=not has_manual_tx)
        if video_path is None and not has_manual_tx:
            raise AWSConfigurationError(
                "AWS Cloud Mode requires an uploaded video, a YouTube link with captions, or a transcript."
            )

        path = Path(video_path) if video_path is not None else None
        display_filename = video_filename or (path.name if path else "transcript_input.txt")
        job_id = generate_job_id("aws")
        job = AnalysisJob(
            job_id=job_id,
            filename=display_filename,
            language_mode=self.settings.transcribe_language_mode,
            status="RUNNING",
        )

        video_result: Optional[VideoExtractionResult] = None
        frame_observations: List[FrameObservation] = []
        warnings: List[str] = []
        aws_notes: List[str] = []
        source_s3_uri: Optional[str] = None
        recipe_s3_uri: Optional[str] = None
        temp_deleted = False
        duration_seconds = 60.0

        try:
            # 1. Local OpenCV keyframe extraction (only when a video file was uploaded)
            if path is not None and enable_visual_analysis:
                if progress_callback:
                    progress_callback(0.08, "Extracting keyframes in the background...")
                processor = VideoProcessor(frame_config) if frame_config else self.video_processor
                video_result = processor.extract_keyframes(
                    video_path=path,
                    job_id=job_id,
                    progress_callback=(
                        (lambda f, m: progress_callback(0.08 + f * 0.17, m))
                        if progress_callback
                        else None
                    ),
                )
                warnings.extend(video_result.extraction_warnings)
                duration_seconds = max(10.0, video_result.metadata.duration_seconds)
            elif path is not None:
                meta = self.video_processor.validate_video(path)
                duration_seconds = max(10.0, meta.duration_seconds)
                warnings.append("Visual frame extraction was disabled for this run.")
            else:
                if progress_callback:
                    progress_callback(0.15, "Using provided transcript / YouTube captions (no video upload needed)...")

            # 2. Upload cooking video to S3 (when Transcribe or S3 output storage is enabled)
            transcript_origin = "aws_transcribe"
            transcription_status = "COMPLETED"
            if path is not None and not has_manual_tx:
                if progress_callback:
                    progress_callback(0.28, "Uploading cooking video securely to Amazon S3...")
                source_s3_uri = self.s3_service.upload_video(
                    local_path=path,
                    job_id=job_id,
                    original_filename=display_filename,
                )
                job.s3_uri = source_s3_uri
                aws_notes.append(f"Uploaded video safely to {source_s3_uri}")

                # 3. Run Amazon Transcribe batch job (gracefully catch unavailable/verification errors)
                if progress_callback:
                    progress_callback(0.40, "Starting Amazon Transcribe (Hindi/English)...")
                try:
                    transcript = self.transcribe_service.start_and_wait(
                        media_s3_uri=source_s3_uri,
                        job_id=job_id,
                        language_options=language_options,
                        progress_callback=(
                            (lambda f, m: progress_callback(0.40 + f * 0.25, m))
                            if progress_callback
                            else None
                        ),
                        delete_job_after=delete_transcribe_job_after,
                    )
                except Exception as tx_exc:
                    err_text = str(tx_exc)
                    tx_status = "UNAVAILABLE" if _is_transcribe_unavailable_error(err_text) else "PENDING_TRANSCRIPT"
                    logger.warning(
                        "Transcribe %s for %s (video preserved at %s): %s",
                        tx_status,
                        display_filename,
                        source_s3_uri,
                        err_text,
                    )
                    # Keep the original video safely in S3 — NEVER delete it or invent a transcript!
                    raise TranscriptionUnavailableError(
                        reason=(
                            f"Amazon Transcribe is currently unavailable ({err_text}). "
                            "Your original video remains safely stored in S3. "
                            "No fake or preset transcript was generated. Provide a manual Hindi, English, "
                            "or Hinglish transcript to resume, or retry once Transcribe is activated."
                        ),
                        source_video_s3_uri=source_s3_uri,
                        video_result=video_result,
                        duration_seconds=duration_seconds,
                        transcription_status=tx_status,
                        warnings=warnings,
                    ) from tx_exc

                if transcript.status != "COMPLETED":
                    fail_reason = transcript.error_message or "Amazon Transcribe did not complete."
                    tx_status = "UNAVAILABLE" if _is_transcribe_unavailable_error(fail_reason) else "PENDING_TRANSCRIPT"
                    raise TranscriptionUnavailableError(
                        reason=(
                            f"Amazon Transcribe could not complete ({fail_reason}). "
                            "Your original video remains safely stored in S3. "
                            "No fake or preset transcript was generated. Provide a manual Hindi, English, "
                            "or Hinglish transcript to resume, or retry once Transcribe is available."
                        ),
                        source_video_s3_uri=source_s3_uri,
                        video_result=video_result,
                        duration_seconds=duration_seconds,
                        transcription_status=tx_status,
                        warnings=warnings,
                    )

                audio_output = AudioProcessingOutput(
                    transcript=transcript,
                    probe_info=self.transcribe_service.probe_audio(path, job_id=job_id),
                    is_mock_transcript=False,
                    transcript_source_label=f"AWS-Generated Transcript (Amazon Transcribe · {self.settings.transcribe_language_mode})",
                    warnings=[],
                )
            else:
                if progress_callback:
                    progress_callback(0.42, "Using manually supplied transcript (skipping Transcribe API call)...")
                manual_text = custom_transcript.strip()
                langs = list(language_options or ["hi-IN", "en-IN"])
                segments = parse_user_transcript(
                    manual_text,
                    duration_seconds=duration_seconds,
                    default_language=langs[0],
                )
                if not segments:
                    raise ValueError("Manual transcript cannot be empty.")
                manual_transcript = TranscriptResult(
                    job_name=f"manual-{job_id}",
                    status="COMPLETED",
                    detected_languages=langs,
                    full_text=" ".join(seg.text for seg in segments),
                    segments=segments,
                )
                audio_output = AudioProcessingOutput(
                    transcript=manual_transcript,
                    probe_info=AudioProbeInfo(notes=["Manually supplied transcript provided; Transcribe skipped."]),
                    is_mock_transcript=False,
                    transcript_source_label="Manually Supplied Transcript (user input — NOT AWS Transcribe)",
                    warnings=["Recipe uses a manually supplied transcript rather than AWS Transcribe output."],
                )
                transcript_origin = "manual"
                transcription_status = "MANUAL_PROVIDED"
                warnings.extend(audio_output.warnings)
                aws_notes.append("Used manually supplied transcript; skipped Transcribe API call.")

            # 4. Optional Bedrock multimodal vision analysis on extracted OpenCV keyframes
            if video_result and video_result.frames and enable_bedrock_vision:
                if progress_callback:
                    progress_callback(0.68, f"Analyzing {len(video_result.frames)} keyframe(s) with Amazon Bedrock Vision...")
                frame_observations, vision_warnings = self.bedrock_service.analyze_frames(video_result.frames)
                warnings.extend(vision_warnings)
            elif video_result and video_result.frames:
                frame_observations = video_result.to_frame_observations()
                aws_notes.append("Used local OpenCV heuristics instead of Bedrock Vision to minimize token spend.")

            # 5. Grounded recipe synthesis (Strands Agent or direct Bedrock Converse)
            engine_name = "strands_agent" if use_strands_agent else "bedrock_converse"
            if progress_callback:
                label = "Strands Agent + Bedrock" if use_strands_agent else "Amazon Bedrock Converse"
                progress_callback(0.82, f"Synthesizing grounded recipe via {label}...")

            if use_strands_agent:
                recipe = self.agent_orchestrator.generate(
                    transcript=audio_output.transcript,
                    frame_observations=frame_observations,
                    recipe_id=job_id,
                    source_video_filename=display_filename,
                    source_video_s3_uri=source_s3_uri,
                    extra_warnings=warnings,
                )
            else:
                recipe = self.bedrock_service.generate(
                    transcript=audio_output.transcript,
                    frame_observations=frame_observations,
                    recipe_id=job_id,
                    source_video_filename=display_filename,
                    source_video_s3_uri=source_s3_uri,
                    extra_warnings=warnings,
                )

            if custom_recipe_name and custom_recipe_name.strip():
                recipe.recipe_name = custom_recipe_name.strip()

            # 6. Store recipe JSON output to S3 (compact, tiny cost)
            if upload_outputs_to_s3 and not self.settings.missing_s3_config():
                if progress_callback:
                    progress_callback(0.92, "Storing structured recipe JSON in Amazon S3...")
                out_key = self.s3_service.build_output_key(job_id, "structured_recipe.json")
                recipe_s3_uri = self.s3_service.upload_json(recipe.model_dump(mode="json"), out_key)
                aws_notes.append(f"Stored recipe JSON at {recipe_s3_uri}")

            # 7. Optional cleanup of temporary uploaded source video in S3
            if delete_temp_video_after and source_s3_uri:
                if self.s3_service.delete_object(source_s3_uri):
                    temp_deleted = True
                    aws_notes.append("Deleted temporary uploaded video from S3 to minimize storage charges.")

            # 8. Local JSON cookbook persistence
            saved = False
            if auto_save_local:
                self.storage_service.save_recipe(recipe)
                saved = True

            job.status = "COMPLETED"
            if progress_callback:
                progress_callback(1.0, "AWS analysis complete!")

            return AWSPipelineResult(
                job=job,
                recipe=recipe,
                audio_output=audio_output,
                video_result=video_result,
                frame_observations=frame_observations,
                saved_to_cookbook=saved,
                is_mock_pipeline=False,
                source_video_s3_uri=source_s3_uri,
                recipe_output_s3_uri=recipe_s3_uri,
                temp_video_deleted=temp_deleted,
                orchestration_engine=engine_name,
                transcription_status=transcription_status,
                transcript_origin=transcript_origin,
                bedrock_usage=self.bedrock_service.usage,
                aws_notes=aws_notes,
            )
        except TranscriptionUnavailableError:
            job.status = "PENDING_TRANSCRIPT"
            raise
        except Exception as exc:
            job.status = "FAILED"
            job.error_message = str(exc)
            logger.exception("AWS pipeline failed for %s: %s", display_filename, exc)
            raise

    def resume_with_manual_transcript(
        self,
        manual_transcript: str,
        video_filename: str,
        job_id: str,
        source_video_s3_uri: Optional[str] = None,
        video_result: Optional[VideoExtractionResult] = None,
        duration_seconds: float = 60.0,
        language_options: Optional[List[str]] = None,
        enable_bedrock_vision: bool = True,
        use_strands_agent: bool = True,
        upload_outputs_to_s3: bool = True,
        auto_save_local: bool = True,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> AWSPipelineResult:
        """Resume a paused job using a user-supplied Hindi/English/Hinglish transcript.

        Reuses the already-uploaded S3 video URI and extracted OpenCV keyframes
        without re-uploading media, re-running Transcribe, or inventing missing text.
        """
        cleaned = (manual_transcript or "").strip()
        if not cleaned:
            raise ValueError(
                "A non-empty manual Hindi, English, or Hinglish transcript is required to resume processing."
            )

        langs = list(language_options or ["hi-IN", "en-IN"])
        segments = parse_user_transcript(
            cleaned,
            duration_seconds=max(10.0, duration_seconds),
            default_language=langs[0],
        )
        if not segments:
            raise ValueError("Manual transcript did not contain any usable instruction lines.")

        transcript = TranscriptResult(
            job_name=f"manual-resume-{job_id}",
            status="COMPLETED",
            detected_languages=langs,
            full_text=" ".join(s.text for s in segments),
            segments=segments,
            raw_transcript_s3_uri=None,
        )
        audio_output = AudioProcessingOutput(
            transcript=transcript,
            probe_info=AudioProbeInfo(
                notes=["Resumed from PENDING_TRANSCRIPT using a manually supplied transcript (Transcribe skipped)."]
            ),
            is_mock_transcript=False,
            transcript_source_label="Manually Supplied Transcript (user input — NOT AWS Transcribe)",
            warnings=[
                "Transcription source: manually supplied by user because Amazon Transcribe was unavailable/pending. "
                "Original video evidence remains preserved in S3."
            ],
        )

        warnings = list(audio_output.warnings)
        aws_notes = ["Resumed job with manually supplied transcript; preserved existing S3 video & frames."]
        if source_video_s3_uri:
            aws_notes.append(f"Original video preserved at {source_video_s3_uri}")

        frame_observations: List[FrameObservation] = []
        if video_result and video_result.frames and enable_bedrock_vision:
            if progress_callback:
                progress_callback(0.55, f"Analyzing {len(video_result.frames)} existing keyframe(s) with Bedrock Vision...")
            frame_observations, vision_warnings = self.bedrock_service.analyze_frames(video_result.frames)
            warnings.extend(vision_warnings)
        elif video_result and video_result.frames:
            frame_observations = video_result.to_frame_observations()
            aws_notes.append("Used existing local OpenCV visual cues (Bedrock Vision disabled).")

        engine_name = "strands_agent" if use_strands_agent else "bedrock_converse"
        if progress_callback:
            progress_callback(0.78, "Synthesizing grounded recipe from manual transcript & video evidence...")

        if use_strands_agent:
            recipe = self.agent_orchestrator.generate(
                transcript=transcript,
                frame_observations=frame_observations,
                recipe_id=job_id,
                source_video_filename=video_filename,
                source_video_s3_uri=source_video_s3_uri,
                extra_warnings=warnings,
            )
        else:
            recipe = self.bedrock_service.generate(
                transcript=transcript,
                frame_observations=frame_observations,
                recipe_id=job_id,
                source_video_filename=video_filename,
                source_video_s3_uri=source_video_s3_uri,
                extra_warnings=warnings,
            )

        recipe_s3_uri: Optional[str] = None
        if upload_outputs_to_s3 and not self.settings.missing_s3_config():
            if progress_callback:
                progress_callback(0.92, "Storing structured recipe JSON in Amazon S3...")
            out_key = self.s3_service.build_output_key(job_id, "structured_recipe.json")
            recipe_s3_uri = self.s3_service.upload_json(recipe.model_dump(mode="json"), out_key)
            aws_notes.append(f"Stored recipe JSON at {recipe_s3_uri}")

        saved = False
        if auto_save_local:
            self.storage_service.save_recipe(recipe)
            saved = True

        job = AnalysisJob(
            job_id=job_id,
            filename=video_filename,
            s3_uri=source_video_s3_uri,
            language_mode="multi" if len(langs) > 1 else "single",
            status="COMPLETED",
        )
        if progress_callback:
            progress_callback(1.0, "Recipe ready (from manually supplied transcript)!")

        return AWSPipelineResult(
            job=job,
            recipe=recipe,
            audio_output=audio_output,
            video_result=video_result,
            frame_observations=frame_observations,
            saved_to_cookbook=saved,
            is_mock_pipeline=False,
            source_video_s3_uri=source_video_s3_uri,
            recipe_output_s3_uri=recipe_s3_uri,
            temp_video_deleted=False,
            orchestration_engine=engine_name,
            transcription_status="MANUAL_PROVIDED",
            transcript_origin="manual",
            bedrock_usage=self.bedrock_service.usage,
            aws_notes=aws_notes,
        )
