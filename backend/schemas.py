"""Pydantic API schemas for the Andaaz Se FastAPI backend."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from models.schemas import FrameObservation, StructuredRecipe, TranscriptResult


class FramePreviewDTO(BaseModel):
    """Serializable keyframe metadata with browser-loadable HTTP URL."""

    frame_index: int
    timestamp_seconds: float
    formatted_timestamp: str
    image_url: str
    width: int
    height: int
    change_score: float
    mean_brightness: float
    warmth_ratio: float
    dominant_tone: str
    selection_reason: str


class JobRecord(BaseModel):
    """Tracks asynchronous video-to-recipe processing state for polling."""

    job_id: str
    filename: str
    mode: Literal["mock", "aws"] = "mock"
    status: Literal["QUEUED", "RUNNING", "PENDING_TRANSCRIPT", "COMPLETED", "FAILED"] = "QUEUED"
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    stage_message: str = "Queued for analysis..."
    error_message: Optional[str] = None
    transcription_status: Optional[str] = None
    transcript_origin: Optional[str] = None
    source_video_s3_uri: Optional[str] = None
    duration_seconds: Optional[float] = None
    recipe_id: Optional[str] = None
    recipe: Optional[StructuredRecipe] = None
    frames: List[FramePreviewDTO] = Field(default_factory=list)
    frame_observations: List[FrameObservation] = Field(default_factory=list)
    transcript: Optional[TranscriptResult] = None
    transcript_source_label: Optional[str] = None
    is_mock_pipeline: bool = True
    aws_metadata: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    # Safe non-secret retry parameters
    retry_params: Dict[str, Any] = Field(default_factory=dict)


class AnalyzeAcceptedResponse(BaseModel):
    job_id: str
    status: str
    mode: str
    message: str


class ResumeTranscriptPayload(BaseModel):
    """User-supplied Hindi, English, or Hinglish transcript to resume a paused job."""

    manual_transcript: str = Field(..., min_length=1)
    language_options: Optional[List[str]] = None


class RecipeUpdatePayload(BaseModel):
    """Fields editable from the React Recipe Details editor."""

    recipe_name: Optional[str] = None
    family_story: Optional[str] = None
    preparation_time: Optional[str] = None
    cooking_time: Optional[str] = None
    grandmas_special_tips: Optional[List[str]] = None
    ingredients: Optional[List[Dict[str, Any]]] = None
    steps: Optional[List[Dict[str, Any]]] = None


class SeedDemoResponse(BaseModel):
    created: int
    recipes: List[StructuredRecipe]


class DeleteResponse(BaseModel):
    deleted: bool
    recipe_id: str


class CacheClearResponse(BaseModel):
    cleared: int
    stats: Dict[str, Any]


class SystemHealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    python_version: str
    opencv_version: str
    fastapi_version: str
    pdf_font: str
    ffmpeg_available: bool
    ffprobe_available: bool
    cookbook_count: int
    recent_jobs_count: int
    storage_status: Dict[str, Any] = Field(default_factory=dict)
    cache_stats: Dict[str, Any]
    aws_config: Dict[str, Any]
    guardrails: List[Dict[str, str]]
    modules: List[Dict[str, str]]
