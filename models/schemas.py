"""Structured Pydantic schemas enforcing evidence grounding and transparency.

Every recipe element distinguishes between:
- `audio`: directly extracted from spoken transcript
- `video`: directly observed in extracted OpenCV frames
- `ai_inferred`: helpful beginner interpretation inferred by Bedrock
- `unknown`: missing measurement, timing, temperature, or unclear detail
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class EvidenceSource(str, Enum):
    """Origin category for every piece of recipe information."""

    AUDIO = "audio"
    VIDEO = "video"
    AI_INFERRED = "ai_inferred"
    UNKNOWN = "unknown"


class TranscriptSegment(BaseModel):
    """Single timestamped spoken instruction segment from Amazon Transcribe."""

    text: str
    start_time: float = Field(ge=0.0, description="Start time in seconds.")
    end_time: float = Field(ge=0.0, description="End time in seconds.")
    language_code: Optional[str] = None
    speaker_label: Optional[str] = None
    approximate_phrases: List[str] = Field(
        default_factory=list,
        description="Detected imprecise Hindi/Hinglish/English quantity or timing expressions.",
    )


class TranscriptResult(BaseModel):
    """Normalized output of speech-to-text processing."""

    job_name: str
    status: str = Field(description="e.g., COMPLETED, FAILED, SKIPPED")
    detected_languages: List[str] = Field(default_factory=list)
    full_text: str = ""
    segments: List[TranscriptSegment] = Field(default_factory=list)
    raw_transcript_s3_uri: Optional[str] = None
    error_message: Optional[str] = None


class FrameObservation(BaseModel):
    """Vision analysis result grounded in a single extracted video frame."""

    frame_index: int = Field(ge=0)
    timestamp_seconds: float = Field(ge=0.0)
    image_path: str
    visible_ingredients: List[str] = Field(default_factory=list)
    cooking_actions: List[str] = Field(default_factory=list)
    color_and_texture_cues: List[str] = Field(default_factory=list)
    utensils_or_heat_cues: List[str] = Field(default_factory=list)
    uncertainty_notes: List[str] = Field(default_factory=list)
    raw_summary: str = ""


class IngredientItem(BaseModel):
    """Ingredient grounded in audio/video with explicit handling of missing quantities."""

    name: str
    original_expression: Optional[str] = Field(
        default=None,
        description="Original spoken phrase, e.g. 'thoda sa ghee'.",
    )
    approximate_quantity: Optional[str] = Field(
        default=None,
        description="Plain-language amount only if supported; never invent exact figures.",
    )
    quantity_specified: bool = False
    source: EvidenceSource = EvidenceSource.UNKNOWN
    notes: str = ""


class RecipeStep(BaseModel):
    """Ordered cooking instruction distinguishing original words from AI guidance."""

    step_number: int = Field(ge=1)
    original_instruction: Optional[str] = Field(
        default=None,
        description="Exact/preserved instruction from speaker when available.",
    )
    instruction: str = Field(description="Clear step grounded in audio/video evidence.")
    duration_note: str = Field(
        default="Not specified in the original video.",
        description="Timing only if observed/spoken; otherwise state it was not specified.",
    )
    visual_indicators: List[str] = Field(default_factory=list)
    beginner_explanation: Optional[str] = Field(
        default=None,
        description="Optional AI-inferred explanation clearly separated from original instruction.",
    )
    source_tags: List[EvidenceSource] = Field(default_factory=list)
    source_timestamps: List[float] = Field(default_factory=list)
    contains_ai_inference: bool = False


class ProvenanceEntry(BaseModel):
    """Single item in the transparency ledger."""

    claim: str
    source: EvidenceSource
    timestamp_seconds: Optional[float] = None
    evidence_excerpt: Optional[str] = None


class TransparencyLedger(BaseModel):
    """Explicit 4-way breakdown required by Andaaz Se's transparency promise."""

    from_audio: List[ProvenanceEntry] = Field(default_factory=list)
    from_video: List[ProvenanceEntry] = Field(default_factory=list)
    ai_inferred: List[ProvenanceEntry] = Field(default_factory=list)
    unknown: List[ProvenanceEntry] = Field(default_factory=list)


class StructuredRecipe(BaseModel):
    """Final structured recipe output saved in the simple MVP cookbook."""

    recipe_id: str
    recipe_name: str
    family_story: Optional[str] = None
    ingredients: List[IngredientItem] = Field(default_factory=list)
    preparation_time: str = "Not specified in the original video."
    cooking_time: str = "Not specified in the original video."
    steps: List[RecipeStep] = Field(default_factory=list)
    visual_cooking_indicators: List[str] = Field(default_factory=list)
    grandmas_special_tips: List[str] = Field(default_factory=list)
    common_mistakes: List[str] = Field(
        default_factory=list,
        description="AI-inferred beginner pitfalls (labeled as inferred in UI).",
    )
    beginner_explanations: List[str] = Field(
        default_factory=list,
        description="AI-inferred beginner guidance (labeled as inferred in UI).",
    )
    transparency: TransparencyLedger = Field(default_factory=TransparencyLedger)
    detected_languages: List[str] = Field(default_factory=list)
    source_video_filename: Optional[str] = None
    source_video_s3_uri: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    analysis_warnings: List[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AnalysisJob(BaseModel):
    """Lightweight state tracker for a single video-to-recipe MVP run."""

    job_id: str
    filename: str
    s3_uri: Optional[str] = None
    language_mode: str = "multi"
    status: str = "CREATED"
    error_message: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
