"""Asynchronous video upload, OpenCV/audio/AI analysis, job polling, and retry routes."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile

from backend.dependencies import (
    get_aws_orchestrator,
    get_job_store,
    get_local_orchestrator,
    get_storage,
    to_frame_url,
)
from backend.routers.auth import get_optional_user
from backend.schemas import (
    AnalyzeAcceptedResponse,
    FramePreviewDTO,
    JobRecord,
    ResumeTranscriptPayload,
)
from config.settings import get_settings
from processing.video_processor import (
    ExtractedFrame,
    FrameExtractionConfig,
    VideoExtractionResult,
    VideoMetadata,
    generate_demo_cooking_video,
)
from services.aws_pipeline import TranscriptionUnavailableError
from services.aws_session import AWSConfigurationError, inspect_local_aws_config
from services.youtube_service import YouTubeTranscriptError, fetch_youtube_transcript
from utils.helpers import format_timestamp, generate_job_id, is_supported_video
from utils.logging_utils import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api", tags=["analyze"])


def _serialize_frames(video_result: Optional[VideoExtractionResult]) -> List[FramePreviewDTO]:
    dtos: List[FramePreviewDTO] = []
    if video_result and video_result.frames:
        for f in video_result.frames:
            dtos.append(
                FramePreviewDTO(
                    frame_index=f.frame_index,
                    timestamp_seconds=f.timestamp_seconds,
                    formatted_timestamp=format_timestamp(f.timestamp_seconds),
                    image_url=to_frame_url(f.image_path),
                    width=f.width,
                    height=f.height,
                    change_score=f.change_score,
                    mean_brightness=f.mean_brightness,
                    warmth_ratio=f.warmth_ratio,
                    dominant_tone=f.dominant_tone,
                    selection_reason=f.selection_reason,
                )
            )
    return dtos


def _run_analysis_worker(
    job_id: str,
    mode: str,
    video_path: Optional[str],
    video_filename: str,
    preset_key: str,
    custom_recipe_name: Optional[str],
    custom_transcript: Optional[str],
    language_options: List[str],
    enable_visual_analysis: bool,
    enable_bedrock_vision: bool,
    use_strands_agent: bool,
    max_frames: int,
    frame_max_width: int,
    change_threshold: float,
    max_duration_seconds: float,
    upload_outputs_to_s3: bool,
    delete_temp_video_after: bool,
    delete_transcribe_job_after: bool,
    auto_save: bool,
    extra_source_notes: Optional[List[str]] = None,
    owner_id: Optional[str] = None,
    owner_name: Optional[str] = None,
) -> None:
    store = get_job_store()
    settings = get_settings()

    def _on_progress(fraction: float, message: str) -> None:
        store.update(job_id, status="RUNNING", progress=round(max(0.0, min(1.0, fraction)), 3), stage_message=message)

    try:
        store.update(job_id, status="RUNNING", progress=0.05, stage_message="Starting processing pipeline...")
        frame_cfg = FrameExtractionConfig(
            max_extracted_frames=max(1, min(20, max_frames)),
            frame_max_width=max(160, min(1280, frame_max_width)),
            frame_jpeg_quality=settings.frame_jpeg_quality,
            frame_change_threshold=max(0.05, min(0.95, change_threshold)),
            max_video_mb=settings.max_video_mb,
            max_video_duration_seconds=max(10.0, float(max_duration_seconds)),
            output_base_dir=settings.frames_dir,
        )

        if mode == "aws":
            aws_orch = get_aws_orchestrator()
            res = aws_orch.run(
                video_path=video_path,
                video_filename=video_filename,
                enable_visual_analysis=enable_visual_analysis,
                enable_bedrock_vision=enable_bedrock_vision,
                use_strands_agent=use_strands_agent,
                frame_config=frame_cfg,
                custom_transcript=custom_transcript,
                custom_recipe_name=custom_recipe_name,
                language_options=language_options,
                auto_save_local=False if owner_id else auto_save,
                upload_outputs_to_s3=upload_outputs_to_s3,
                delete_temp_video_after=delete_temp_video_after,
                delete_transcribe_job_after=delete_transcribe_job_after,
                progress_callback=_on_progress,
            )
            aws_meta = {
                "orchestration_engine": res.orchestration_engine,
                "source_video_s3_uri": res.source_video_s3_uri,
                "recipe_output_s3_uri": res.recipe_output_s3_uri,
                "temp_video_deleted": res.temp_video_deleted,
                "bedrock_usage": res.bedrock_usage.model_dump() if res.bedrock_usage else None,
                "notes": res.aws_notes,
            }
        else:
            local_orch = get_local_orchestrator()
            res = local_orch.run(
                video_path=video_path,
                video_filename=video_filename,
                enable_visual_analysis=enable_visual_analysis,
                frame_config=frame_cfg,
                custom_transcript=custom_transcript,
                preset_key=preset_key,
                custom_recipe_name=custom_recipe_name,
                language_options=language_options,
                auto_save=False if owner_id else auto_save,
                progress_callback=_on_progress,
            )
            aws_meta = {"orchestration_engine": "local_mock"}

        if extra_source_notes:
            res.recipe.analysis_warnings = list(extra_source_notes) + list(res.recipe.analysis_warnings)

        if owner_id:
            res.recipe = res.recipe.model_copy(update={"owner_id": owner_id, "owner_name": owner_name})
            if auto_save:
                get_storage().save_recipe(res.recipe)

        frame_dtos = _serialize_frames(res.video_result)
        tx_status = getattr(res, "transcription_status", "MANUAL_PROVIDED" if custom_transcript else "COMPLETED")
        tx_origin = getattr(
            res,
            "transcript_origin",
            "manual" if custom_transcript else ("mock_demo" if res.is_mock_pipeline else "aws_transcribe"),
        )

        store.update(
            job_id,
            status="COMPLETED",
            progress=1.0,
            stage_message="Recipe ready!",
            error_message=None,
            transcription_status=tx_status,
            transcript_origin=tx_origin,
            source_video_s3_uri=getattr(res, "source_video_s3_uri", None),
            recipe_id=res.recipe.recipe_id,
            recipe=res.recipe,
            frames=frame_dtos,
            frame_observations=res.frame_observations,
            transcript=res.audio_output.transcript,
            transcript_source_label=res.audio_output.transcript_source_label,
            is_mock_pipeline=res.is_mock_pipeline,
            aws_metadata=aws_meta,
            warnings=res.recipe.analysis_warnings,
        )
    except TranscriptionUnavailableError as exc:
        frame_dtos = _serialize_frames(exc.video_result)
        # Preserve original frames & S3 video URI; NEVER attach fake transcript or recipe!
        saved_retry = dict(store.get(job_id).retry_params) if store.get(job_id) else {}
        if exc.video_result:
            saved_retry["saved_video_result"] = exc.video_result.model_dump(mode="json")
        store.update(
            job_id,
            status="PENDING_TRANSCRIPT",
            progress=0.45,
            stage_message="Transcription unavailable — waiting for manual transcript or retry.",
            error_message=exc.reason,
            transcription_status=exc.transcription_status,
            transcript_origin="unavailable",
            source_video_s3_uri=exc.source_video_s3_uri,
            duration_seconds=exc.duration_seconds,
            frames=frame_dtos,
            frame_observations=exc.video_result.to_frame_observations() if exc.video_result else [],
            transcript=None,
            transcript_source_label="Unavailable — awaiting manual transcript or Transcribe retry",
            recipe=None,
            recipe_id=None,
            aws_metadata={
                "source_video_s3_uri": exc.source_video_s3_uri,
                "temp_video_deleted": False,
                "notes": ["Original video safely preserved in S3; no fake transcript generated."],
            },
            warnings=exc.warnings,
            retry_params=saved_retry,
        )
    except Exception as exc:
        logger.exception("Background job %s failed: %s", job_id, exc)
        store.update(
            job_id,
            status="FAILED",
            stage_message="Processing failed",
            error_message=str(exc),
        )


@router.post("/recipes/analyze", response_model=AnalyzeAcceptedResponse)
async def start_analysis(
    request: Request,
    background_tasks: BackgroundTasks,
    file: Optional[UploadFile] = File(default=None),
    mode: str = Form(default="mock"),
    video_source: str = Form(default="upload"),
    recipe_name: str = Form(default=""),
    youtube_url: str = Form(default=""),
    preset_key: str = Form(default=""),
    custom_transcript: str = Form(default=""),
    language_options: str = Form(default="hi-IN,en-IN"),
    preferred_language: str = Form(default="hinglish"),
    enable_visual_analysis: bool = Form(default=True),
    enable_bedrock_vision: bool = Form(default=True),
    use_strands_agent: bool = Form(default=True),
    max_frames: int = Form(default=8),
    frame_max_width: int = Form(default=768),
    change_threshold: float = Form(default=0.28),
    max_duration_seconds: float = Form(default=300.0),
    upload_outputs_to_s3: bool = Form(default=True),
    delete_temp_video_after: bool = Form(default=True),
    delete_transcribe_job_after: bool = Form(default=False),
    auto_save: bool = Form(default=True),
    aws_cost_confirmed: bool = Form(default=False),
) -> AnalyzeAcceptedResponse:
    """Queue a local mock or AWS cloud cooking-video, YouTube, or transcript analysis job."""
    settings = get_settings()
    settings.ensure_local_dirs()

    normalized_mode = "aws" if mode.lower() == "aws" else "mock"
    # Map user-friendly preferred language choice cleanly
    pref_lang = (preferred_language or "hinglish").strip().lower()
    if pref_lang == "hi":
        langs = ["hi-IN"]
    elif pref_lang == "en":
        langs = ["en-IN"]
    else:
        langs = [x.strip() for x in language_options.split(",") if x.strip()] or ["hi-IN", "en-IN"]

    clean_recipe_name = recipe_name.strip() or None
    tx_text = custom_transcript.strip() or None
    extra_notes: List[str] = []

    if normalized_mode == "aws":
        if not aws_cost_confirmed:
            raise HTTPException(
                status_code=400,
                detail="Please confirm AWS API approval before starting a live AWS Cloud Mode job.",
            )
        aws_report = inspect_local_aws_config(settings)
        need_video_tx = video_source == "upload" and not tx_text
        missing_list = (
            aws_report.missing_for_s3 + aws_report.missing_for_transcribe + aws_report.missing_for_bedrock
            if need_video_tx
            else aws_report.missing_for_bedrock
        )
        missing = sorted(set(missing_list))
        if missing or not aws_report.credentials_found:
            raise HTTPException(
                status_code=400,
                detail=(
                    "AWS Cloud Mode is not configured yet. "
                    + (f"Missing in .env: {', '.join(missing)}. " if missing else "")
                    + ("" if aws_report.credentials_found else "No local AWS credentials detected. ")
                    + "Switch to Local Mock Mode or complete AWS_SETUP.md."
                ),
            )

    job_id = generate_job_id("job")
    current_user = get_optional_user(request)
    if current_user is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in or sign up to use Nuskha Lab.",
        )
    target_path: Optional[Path] = None
    display_name = clean_recipe_name or (f"{preset_key}_demo.mp4" if preset_key else "recipe_input.txt")

    if video_source == "youtube":
        try:
            yt = fetch_youtube_transcript(youtube_url, preferred_language=pref_lang)
        except YouTubeTranscriptError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        tx_text = yt.formatted_transcript
        if not clean_recipe_name and yt.title:
            clean_recipe_name = yt.title
        display_name = yt.title or f"youtube_{yt.video_id}"
        enable_visual_analysis = False
        extra_notes.extend(yt.warnings)
    elif video_source == "upload":
        if file is None or not file.filename:
            raise HTTPException(status_code=400, detail="Please upload an MP4 or MOV cooking video file.")
        if not is_supported_video(file.filename):
            raise HTTPException(status_code=400, detail="Unsupported format. Only MP4 and MOV files are allowed.")
        data = await file.read()
        size_mb = len(data) / (1024.0 * 1024.0)
        if size_mb <= 0:
            raise HTTPException(status_code=400, detail="Uploaded video file is empty.")
        if size_mb > settings.max_video_mb:
            raise HTTPException(
                status_code=400,
                detail=f"File size ({size_mb:.1f} MB) exceeds limit ({settings.max_video_mb} MB).",
            )
        target_path = get_local_orchestrator().save_uploaded_video(file.filename, data, job_id)
        display_name = file.filename
    elif video_source == "demo_video":
        demo_path = settings.local_data_dir / "demo_cooking_clip.mp4"
        if not demo_path.exists():
            generate_demo_cooking_video(demo_path, duration_seconds=12.0, fps=10.0)
        target_path = demo_path
        display_name = demo_path.name
    elif video_source == "preset":
        # Transcript-only mode: require actual pasted transcript unless a legacy preset_key is explicitly passed
        if not tx_text and not preset_key:
            raise HTTPException(
                status_code=400,
                detail="Please paste your cooking transcript / spoken steps to generate a recipe book.",
            )
        enable_visual_analysis = False
        display_name = f"{clean_recipe_name or 'transcript'}.txt"
    elif normalized_mode == "aws":
        raise HTTPException(
            status_code=400,
            detail="Please provide an MP4/MOV video, a YouTube link with captions, or a transcript.",
        )

    retry_params = {
        "mode": normalized_mode,
        "video_path": str(target_path) if target_path else None,
        "video_filename": display_name,
        "preset_key": preset_key if not clean_recipe_name else "",
        "custom_recipe_name": clean_recipe_name,
        "custom_transcript": tx_text,
        "language_options": langs,
        "enable_visual_analysis": enable_visual_analysis,
        "enable_bedrock_vision": enable_bedrock_vision,
        "use_strands_agent": use_strands_agent,
        "max_frames": max_frames,
        "frame_max_width": frame_max_width,
        "change_threshold": change_threshold,
        "max_duration_seconds": max_duration_seconds,
        "upload_outputs_to_s3": upload_outputs_to_s3,
        "delete_temp_video_after": delete_temp_video_after,
        "delete_transcribe_job_after": delete_transcribe_job_after,
        "auto_save": auto_save,
        "extra_source_notes": extra_notes,
        "owner_id": current_user.email if current_user else None,
        "owner_name": current_user.name if current_user else None,
    }

    get_job_store().upsert(
        JobRecord(
            job_id=job_id,
            filename=display_name,
            mode=normalized_mode,  # type: ignore[arg-type]
            status="QUEUED",
            progress=0.0,
            stage_message="Queued for analysis...",
            is_mock_pipeline=(normalized_mode == "mock"),
            retry_params=retry_params,
        )
    )

    background_tasks.add_task(
        _run_analysis_worker,
        job_id=job_id,
        **retry_params,
    )

    return AnalyzeAcceptedResponse(
        job_id=job_id,
        status="QUEUED",
        mode=normalized_mode,
        message="Analysis job started.",
    )


def _run_resume_worker(
    job_id: str,
    manual_transcript: str,
    language_options: List[str],
) -> None:
    store = get_job_store()
    existing = store.get(job_id)
    if existing is None:
        return

    def _on_progress(fraction: float, message: str) -> None:
        store.update(job_id, status="RUNNING", progress=round(max(0.0, min(1.0, fraction)), 3), stage_message=message)

    try:
        params = dict(existing.retry_params or {})
        raw_vr = params.get("saved_video_result")
        video_result = VideoExtractionResult.model_validate(raw_vr) if isinstance(raw_vr, dict) else None

        store.update(
            job_id,
            status="RUNNING",
            progress=0.50,
            stage_message="Resuming processing with manually supplied transcript...",
            error_message=None,
        )
        aws_orch = get_aws_orchestrator()
        res = aws_orch.resume_with_manual_transcript(
            manual_transcript=manual_transcript,
            video_filename=existing.filename,
            job_id=job_id,
            source_video_s3_uri=existing.source_video_s3_uri,
            video_result=video_result,
            duration_seconds=float(existing.duration_seconds or 60.0),
            language_options=language_options,
            enable_bedrock_vision=bool(params.get("enable_bedrock_vision", True)),
            use_strands_agent=bool(params.get("use_strands_agent", True)),
            upload_outputs_to_s3=bool(params.get("upload_outputs_to_s3", True)),
            auto_save_local=bool(params.get("auto_save", True)),
            progress_callback=_on_progress,
        )

        store.update(
            job_id,
            status="COMPLETED",
            progress=1.0,
            stage_message="Recipe ready (from manually supplied transcript)!",
            error_message=None,
            transcription_status="MANUAL_PROVIDED",
            transcript_origin="manual",
            source_video_s3_uri=res.source_video_s3_uri,
            recipe_id=res.recipe.recipe_id,
            recipe=res.recipe,
            frames=_serialize_frames(res.video_result) or existing.frames,
            frame_observations=res.frame_observations,
            transcript=res.audio_output.transcript,
            transcript_source_label=res.audio_output.transcript_source_label,
            is_mock_pipeline=False,
            aws_metadata={
                "orchestration_engine": res.orchestration_engine,
                "source_video_s3_uri": res.source_video_s3_uri,
                "recipe_output_s3_uri": res.recipe_output_s3_uri,
                "temp_video_deleted": False,
                "bedrock_usage": res.bedrock_usage.model_dump() if res.bedrock_usage else None,
                "notes": res.aws_notes,
            },
            warnings=res.recipe.analysis_warnings,
        )
    except Exception as exc:
        logger.exception("Resume job %s failed: %s", job_id, exc)
        store.update(
            job_id,
            status="FAILED",
            stage_message="Failed while resuming with manual transcript.",
            error_message=str(exc),
        )


@router.post("/recipes/analyze/{job_id}/resume", response_model=AnalyzeAcceptedResponse)
def resume_analysis_with_transcript(
    job_id: str,
    payload: ResumeTranscriptPayload,
    background_tasks: BackgroundTasks,
    request: Request,
) -> AnalyzeAcceptedResponse:
    """Resume a PENDING_TRANSCRIPT job with a user-supplied Hindi/English/Hinglish transcript."""
    if get_optional_user(request) is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in or sign up to use Nuskha Lab.",
        )
    cleaned = (payload.manual_transcript or "").strip()
    if not cleaned:
        raise HTTPException(
            status_code=400,
            detail="Please provide a non-empty Hindi, English, or Hinglish transcript.",
        )

    store = get_job_store()
    existing = store.get(job_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if existing.status not in {"PENDING_TRANSCRIPT", "FAILED"}:
        raise HTTPException(
            status_code=400,
            detail=f"Job '{job_id}' is currently '{existing.status}' and cannot be resumed with a manual transcript.",
        )

    langs = payload.language_options or (existing.retry_params or {}).get("language_options") or ["hi-IN", "en-IN"]
    store.update(
        job_id,
        status="QUEUED",
        stage_message="Manual transcript received — resuming pipeline...",
        transcription_status="MANUAL_PROVIDED",
        transcript_origin="manual",
        error_message=None,
    )
    background_tasks.add_task(_run_resume_worker, job_id, cleaned, langs)
    return AnalyzeAcceptedResponse(
        job_id=job_id,
        status="QUEUED",
        mode=existing.mode,
        message="Resuming job with manually supplied transcript.",
    )


@router.post("/recipes/analyze/{job_id}/retry", response_model=AnalyzeAcceptedResponse)
def retry_analysis(
    job_id: str,
    background_tasks: BackgroundTasks,
    request: Request,
) -> AnalyzeAcceptedResponse:
    if get_optional_user(request) is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in or sign up to use Nuskha Lab.",
        )
    store = get_job_store()
    existing = store.get(job_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if not existing.retry_params:
        raise HTTPException(status_code=400, detail="Retry parameters are unavailable for this job.")

    new_job_id = generate_job_id("retry")
    params = {k: v for k, v in dict(existing.retry_params).items() if k != "saved_video_result"}
    store.upsert(
        JobRecord(
            job_id=new_job_id,
            filename=existing.filename,
            mode=existing.mode,
            status="QUEUED",
            progress=0.0,
            stage_message="Retrying analysis...",
            is_mock_pipeline=existing.is_mock_pipeline,
            retry_params=params,
        )
    )
    background_tasks.add_task(_run_analysis_worker, job_id=new_job_id, **params)
    return AnalyzeAcceptedResponse(
        job_id=new_job_id,
        status="QUEUED",
        mode=existing.mode,
        message="Retry job queued.",
    )


@router.get("/jobs", response_model=List[JobRecord])
def list_jobs() -> List[JobRecord]:
    return get_job_store().list_jobs()


@router.get("/jobs/{job_id}", response_model=JobRecord)
def get_job_status(job_id: str) -> JobRecord:
    record = get_job_store().get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return record
