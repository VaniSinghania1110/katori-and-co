"""Modular OpenCV keyframe extractor for Andaaz Se (local MVP).

This module is completely independent of AWS services and UI code. It inspects
an MP4/MOV cooking video, computes basic visual metadata, detects scene changes
using HSV histogram correlation, saves resized JPEG keyframes locally, and
produces lightweight OpenCV heuristic visual cues (clearly labeled as local
heuristics rather than vision-LLM output).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import cv2
import numpy as np
from pydantic import BaseModel, Field

from config.settings import Settings, get_settings
from models.schemas import FrameObservation
from utils.helpers import (
    ALLOWED_VIDEO_EXTENSIONS,
    format_timestamp,
    generate_job_id,
    is_supported_video,
)
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class VideoValidationError(ValueError):
    """Raised when an input video cannot be validated or decoded."""


class VideoMetadata(BaseModel):
    """Basic technical metadata extracted from a cooking video via OpenCV."""

    filename: str
    file_path: str
    file_size_mb: float = Field(ge=0.0)
    duration_seconds: float = Field(ge=0.0)
    fps: float = Field(ge=0.0)
    total_frames: int = Field(ge=0)
    width: int = Field(ge=0)
    height: int = Field(ge=0)


class ExtractedFrame(BaseModel):
    """Single keyframe saved locally with OpenCV-derived visual metrics."""

    frame_index: int = Field(ge=0)
    timestamp_seconds: float = Field(ge=0.0)
    image_path: str
    width: int = Field(ge=0)
    height: int = Field(ge=0)
    change_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Normalized HSV histogram difference from previous kept keyframe (0=identical, 1=completely different).",
    )
    mean_brightness: float = Field(ge=0.0, le=255.0)
    warmth_ratio: float = Field(
        ge=0.0,
        le=1.0,
        description="Fraction of pixels in warm yellow/orange/red hues (rough cooking/browning heuristic).",
    )
    dominant_tone: str = ""
    selection_reason: str = "scene_change"

    @property
    def formatted_timestamp(self) -> str:
        return format_timestamp(self.timestamp_seconds)


class VideoExtractionResult(BaseModel):
    """Complete output of the modular OpenCV frame extraction step."""

    job_id: str
    metadata: VideoMetadata
    frames: List[ExtractedFrame] = Field(default_factory=list)
    output_dir: str
    sampled_frame_count: int = 0
    extraction_warnings: List[str] = Field(default_factory=list)
    enabled: bool = True

    def to_frame_observations(self) -> List[FrameObservation]:
        """Convert OpenCV keyframes into schema-compatible FrameObservation records.

        Note: These observations contain ONLY local OpenCV visual cues (color tone,
        brightness, scene transition), never fabricated ingredient detections.
        """
        observations: List[FrameObservation] = []
        for idx, frame in enumerate(self.frames):
            cues = [f"Dominant tone: {frame.dominant_tone}"]
            if frame.mean_brightness < 70:
                cues.append("Low lighting / darker frame detected")
            elif frame.mean_brightness > 195:
                cues.append("Very bright frame / possible high glare or steam")
            else:
                cues.append(f"Balanced brightness ({frame.mean_brightness:.0f}/255)")

            if frame.warmth_ratio >= 0.45:
                cues.append("Strong warm hue ratio (may indicate spices, oil, roasting, or golden browning)")
            elif frame.warmth_ratio >= 0.22:
                cues.append("Moderate warm tones visible")

            actions: List[str] = []
            if idx == 0:
                actions.append("Opening visual state captured")
            elif frame.selection_reason == "scene_change":
                actions.append(f"Significant visual scene shift detected (score {frame.change_score:.2f})")
            else:
                actions.append("Periodic fallback frame sampled for visual coverage")

            observations.append(
                FrameObservation(
                    frame_index=frame.frame_index,
                    timestamp_seconds=round(frame.timestamp_seconds, 2),
                    image_path=frame.image_path,
                    visible_ingredients=[],
                    cooking_actions=actions,
                    color_and_texture_cues=cues,
                    utensils_or_heat_cues=[],
                    uncertainty_notes=[
                        "Extracted locally via OpenCV color/brightness heuristics only; no vision AI model was run."
                    ],
                    raw_summary=(
                        f"Frame at {frame.formatted_timestamp}: {frame.dominant_tone}, "
                        f"brightness {frame.mean_brightness:.0f}/255, "
                        f"change score {frame.change_score:.2f}."
                    ),
                )
            )
        return observations


@dataclass
class FrameExtractionConfig:
    """Per-run override configuration for VideoProcessor."""

    max_extracted_frames: int = 10
    frame_max_width: int = 768
    frame_jpeg_quality: int = 80
    frame_change_threshold: float = 0.28
    max_video_mb: int = 200
    max_video_duration_seconds: float = 300.0
    min_frames: int = 3
    sample_interval_seconds: float = 1.0
    output_base_dir: Path = field(default_factory=lambda: Path("data/frames"))

    @classmethod
    def from_settings(cls, settings: Optional[Settings] = None) -> "FrameExtractionConfig":
        cfg = settings or get_settings()
        return cls(
            max_extracted_frames=max(1, cfg.max_extracted_frames),
            frame_max_width=max(160, cfg.frame_max_width),
            frame_jpeg_quality=min(100, max(30, cfg.frame_jpeg_quality)),
            frame_change_threshold=min(1.0, max(0.05, cfg.frame_change_threshold)),
            max_video_mb=max(1, cfg.max_video_mb),
            output_base_dir=cfg.frames_dir,
        )


def _compute_hsv_histogram(frame_bgr: np.ndarray) -> np.ndarray:
    """Compute a normalized 2D Hue-Saturation histogram for scene-change scoring."""
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [32, 32], [0, 180, 0, 256])
    cv2.normalize(hist, hist, alpha=0.0, beta=1.0, norm_type=cv2.NORM_MINMAX)
    return hist


def _histogram_distance(hist_a: np.ndarray, hist_b: np.ndarray) -> float:
    """Return normalized difference in [0.0, 1.0] using correlation distance."""
    corr = float(cv2.compareHist(hist_a, hist_b, cv2.HISTCMP_CORREL))
    # Correlation is in [-1, 1]; map to [0, 1] difference
    diff = (1.0 - max(-1.0, min(1.0, corr))) / 2.0
    return float(max(0.0, min(1.0, diff * 2.0)))


def _analyze_frame_tone(frame_bgr: np.ndarray) -> Tuple[float, float, str]:
    """Compute simple local brightness, warmth ratio, and dominant tone description."""
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    hue = hsv[:, :, 0]
    sat = hsv[:, :, 1]
    val = hsv[:, :, 2]

    mean_brightness = float(np.mean(val))
    colorful_mask = sat > 45
    colorful_count = int(np.sum(colorful_mask))

    # OpenCV Hue range is 0..179; warm reds/oranges/yellows are roughly 0..38 and 160..179
    warm_mask = colorful_mask & (((hue >= 0) & (hue <= 38)) | (hue >= 160))
    warmth_ratio = float(np.sum(warm_mask) / max(1, frame_bgr.shape[0] * frame_bgr.shape[1]))

    if colorful_count < 0.08 * frame_bgr.shape[0] * frame_bgr.shape[1]:
        if mean_brightness > 175:
            tone = "bright neutral / light surface"
        elif mean_brightness < 75:
            tone = "dark neutral / shadowed surface"
        else:
            tone = "neutral / muted tone"
        return mean_brightness, warmth_ratio, tone

    green_mask = colorful_mask & (hue > 38) & (hue <= 85)
    cool_mask = colorful_mask & (hue > 85) & (hue < 160)

    warm_pct = float(np.sum(warm_mask)) / colorful_count
    green_pct = float(np.sum(green_mask)) / colorful_count
    cool_pct = float(np.sum(cool_mask)) / colorful_count

    if warm_pct >= max(green_pct, cool_pct):
        if mean_brightness < 120:
            tone = "deep warm / spiced brown tone"
        else:
            tone = "warm golden / amber tone"
    elif green_pct >= cool_pct:
        tone = "fresh green / herbal tone"
    else:
        tone = "cool slate / blue tone"

    return mean_brightness, warmth_ratio, tone


def _resize_frame(frame_bgr: np.ndarray, max_width: int) -> np.ndarray:
    """Downscale frame proportionally if wider than max_width."""
    height, width = frame_bgr.shape[:2]
    if width <= max_width or width <= 0:
        return frame_bgr
    scale = max_width / float(width)
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    return cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)


class VideoProcessor:
    """Modular OpenCV processor for validating videos and extracting keyframes."""

    def __init__(self, config: Optional[FrameExtractionConfig] = None) -> None:
        self.config = config or FrameExtractionConfig.from_settings()

    def validate_video(self, video_path: Path | str) -> VideoMetadata:
        """Validate video existence, extension, file size, and OpenCV readability."""
        path = Path(video_path)
        if not path.exists() or not path.is_file():
            raise VideoValidationError(f"Video file not found: {path}")

        if not is_supported_video(path.name):
            allowed = ", ".join(sorted(ext.upper().lstrip(".") for ext in ALLOWED_VIDEO_EXTENSIONS))
            raise VideoValidationError(
                f"Unsupported video format '{path.suffix}'. Allowed formats: {allowed}."
            )

        file_size_mb = path.stat().st_size / (1024.0 * 1024.0)
        if file_size_mb <= 0:
            raise VideoValidationError("Video file is empty (0 bytes).")
        if file_size_mb > self.config.max_video_mb:
            raise VideoValidationError(
                f"Video size ({file_size_mb:.1f} MB) exceeds the configured limit of {self.config.max_video_mb} MB."
            )

        cap = cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened():
                raise VideoValidationError(
                    f"OpenCV could not open '{path.name}'. Ensure the file is a valid MP4 or MOV video."
                )

            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

            if total_frames <= 0 or width <= 0 or height <= 0:
                raise VideoValidationError(
                    f"Video '{path.name}' does not contain readable frame metadata."
                )

            safe_fps = fps if fps > 0.0 else 25.0
            duration_seconds = max(0.0, total_frames / safe_fps)
            if self.config.max_video_duration_seconds > 0 and duration_seconds > self.config.max_video_duration_seconds:
                raise VideoValidationError(
                    f"Video duration ({duration_seconds:.0f}s) exceeds the configured cost-safety limit of "
                    f"{self.config.max_video_duration_seconds:.0f}s. Trim the clip or raise the duration limit."
                )

            return VideoMetadata(
                filename=path.name,
                file_path=str(path.resolve()),
                file_size_mb=round(file_size_mb, 3),
                duration_seconds=round(duration_seconds, 2),
                fps=round(safe_fps, 2),
                total_frames=total_frames,
                width=width,
                height=height,
            )
        finally:
            cap.release()

    def extract_keyframes(
        self,
        video_path: Path | str,
        job_id: Optional[str] = None,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> VideoExtractionResult:
        """Extract representative keyframes using HSV scene-change detection."""
        run_id = job_id or generate_job_id("video")
        metadata = self.validate_video(video_path)
        output_dir = self.config.output_base_dir / run_id
        output_dir.mkdir(parents=True, exist_ok=True)

        warnings: List[str] = []
        max_frames = max(1, self.config.max_extracted_frames)
        sample_step = max(1, int(round(metadata.fps * self.config.sample_interval_seconds)))

        # Adapt sample step for long videos so extraction stays fast on CPU
        max_samples = 180
        estimated_samples = max(1, metadata.total_frames // sample_step)
        if estimated_samples > max_samples:
            sample_step = max(1, metadata.total_frames // max_samples)

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise VideoValidationError(f"OpenCV could not reopen '{metadata.filename}'.")

        candidates: List[Tuple[int, float, float, str, np.ndarray]] = []
        prev_hist: Optional[np.ndarray] = None
        sampled_count = 0

        try:
            indices = list(range(0, metadata.total_frames, sample_step))
            if indices and indices[-1] != metadata.total_frames - 1:
                indices.append(metadata.total_frames - 1)

            total_indices = max(1, len(indices))
            for idx_pos, frame_idx in enumerate(indices):
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                ok, frame_bgr = cap.read()
                if not ok or frame_bgr is None:
                    continue

                sampled_count += 1
                timestamp = frame_idx / max(0.01, metadata.fps)
                hist = _compute_hsv_histogram(frame_bgr)

                if prev_hist is None:
                    score = 1.0
                    reason = "opening_frame"
                    keep = True
                else:
                    score = _histogram_distance(prev_hist, hist)
                    reason = "scene_change"
                    keep = score >= self.config.frame_change_threshold

                if keep:
                    candidates.append((frame_idx, timestamp, score, reason, frame_bgr.copy()))
                    prev_hist = hist

                if progress_callback:
                    progress_callback(
                        min(0.75, (idx_pos + 1) / total_indices * 0.75),
                        f"Scanning frames ({idx_pos + 1}/{total_indices})...",
                    )

            # Fallback: if scene-change yields fewer than min_frames, add evenly spaced frames
            target_min = min(self.config.min_frames, max_frames, max(1, metadata.total_frames))
            if len(candidates) < target_min:
                existing_indices = {c[0] for c in candidates}
                fallback_positions = np.linspace(
                    0, max(0, metadata.total_frames - 1), num=target_min, dtype=int
                )
                for fb_idx in fallback_positions:
                    fb_int = int(fb_idx)
                    if fb_int in existing_indices:
                        continue
                    cap.set(cv2.CAP_PROP_POS_FRAMES, fb_int)
                    ok, frame_bgr = cap.read()
                    if not ok or frame_bgr is None:
                        continue
                    fb_ts = fb_int / max(0.01, metadata.fps)
                    candidates.append((fb_int, fb_ts, 0.0, "even_fallback", frame_bgr.copy()))
                    existing_indices.add(fb_int)
                if len(candidates) > 1:
                    warnings.append(
                        "Few strong scene changes were detected; evenly spaced fallback frames were added for coverage."
                    )
        finally:
            cap.release()

        if not candidates:
            raise VideoValidationError(f"No readable frames could be extracted from '{metadata.filename}'.")

        # Sort chronologically and cap to max_extracted_frames (keep first, last, and highest-change middle frames)
        candidates.sort(key=lambda item: item[0])
        if len(candidates) > max_frames:
            if max_frames == 1:
                selected = [candidates[0]]
            elif max_frames == 2:
                selected = [candidates[0], candidates[-1]]
            else:
                first_item = candidates[0]
                last_item = candidates[-1]
                middle = sorted(candidates[1:-1], key=lambda item: item[2], reverse=True)
                chosen_middle = sorted(middle[: max_frames - 2], key=lambda item: item[0])
                selected = [first_item] + chosen_middle + [last_item]
        else:
            selected = candidates

        extracted_frames: List[ExtractedFrame] = []
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), int(self.config.frame_jpeg_quality)]

        for seq, (frame_idx, timestamp, score, reason, frame_bgr) in enumerate(selected):
            resized = _resize_frame(frame_bgr, self.config.frame_max_width)
            brightness, warmth_ratio, dominant_tone = _analyze_frame_tone(resized)
            frame_name = f"frame_{seq:02d}_{int(round(timestamp)):04d}s.jpg"
            out_path = output_dir / frame_name
            saved = cv2.imwrite(str(out_path), resized, encode_params)
            if not saved:
                warnings.append(f"Failed to write keyframe {frame_name}.")
                continue

            extracted_frames.append(
                ExtractedFrame(
                    frame_index=frame_idx,
                    timestamp_seconds=round(timestamp, 2),
                    image_path=str(out_path.resolve()),
                    width=int(resized.shape[1]),
                    height=int(resized.shape[0]),
                    change_score=round(float(score), 3),
                    mean_brightness=round(brightness, 1),
                    warmth_ratio=round(warmth_ratio, 3),
                    dominant_tone=dominant_tone,
                    selection_reason=reason,
                )
            )
            if progress_callback:
                progress_callback(
                    0.75 + ((seq + 1) / len(selected)) * 0.25,
                    f"Saved keyframe {seq + 1}/{len(selected)}",
                )

        logger.info(
            "Extracted %d keyframes from %s (duration %.1fs, sampled %d frames)",
            len(extracted_frames),
            metadata.filename,
            metadata.duration_seconds,
            sampled_count,
        )

        return VideoExtractionResult(
            job_id=run_id,
            metadata=metadata,
            frames=extracted_frames,
            output_dir=str(output_dir.resolve()),
            sampled_frame_count=sampled_count,
            extraction_warnings=warnings,
            enabled=True,
        )


def generate_demo_cooking_video(
    output_path: Path | str,
    duration_seconds: float = 12.0,
    fps: float = 10.0,
    width: int = 640,
    height: int = 360,
) -> Path:
    """Create a lightweight synthetic MP4 cooking storyboard video for local testing.

    Each scene shifts color, shapes, and text captions to exercise OpenCV
    scene-change detection, tone analysis, and timestamp alignment without
    requiring an external video download.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out), fourcc, fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError("Could not initialize OpenCV VideoWriter for demo MP4.")

    scenes = [
        ("Scene 1: Gather Ingredients", "Dal, ghee, jeera, haldi, tomato", (225, 236, 244), (70, 120, 160)),
        ("Scene 2: Heat Ghee & Temper", "Thoda sa ghee + jeera crackle", (80, 165, 225), (30, 80, 180)),
        ("Scene 3: Saute Onions & Tomato", "Jab tak colour change na ho", (65, 110, 210), (35, 60, 165)),
        ("Scene 4: Simmer Dal", "Dhimi aanch par pakayein", (55, 175, 215), (40, 110, 150)),
        ("Scene 5: Coriander Garnish", "Ready to serve warm!", (95, 165, 95), (40, 110, 50)),
    ]

    total_frames = max(len(scenes), int(round(duration_seconds * fps)))
    frames_per_scene = max(1, total_frames // len(scenes))

    try:
        for i in range(total_frames):
            scene_idx = min(len(scenes) - 1, i // frames_per_scene)
            title, subtitle, bg_bgr, accent_bgr = scenes[scene_idx]

            canvas = np.full((height, width, 3), bg_bgr, dtype=np.uint8)
            # Subtle pan/pot circle animation
            cx = width // 2
            cy = height // 2 + 12
            radius = 96 + int(6 * np.sin(i * 0.45))
            cv2.circle(canvas, (cx, cy), radius + 16, (45, 45, 50), thickness=6)
            cv2.circle(canvas, (cx, cy), radius, accent_bgr, thickness=-1)
            cv2.circle(canvas, (cx - 24, cy - 18), 16, (235, 245, 250), thickness=-1)
            cv2.circle(canvas, (cx + 26, cy + 12), 12, (205, 225, 240), thickness=-1)

            # Header bar
            cv2.rectangle(canvas, (0, 0), (width, 54), (35, 32, 30), thickness=-1)
            cv2.putText(canvas, "ANDAAZ SE  |  DEMO COOKING CLIP", (18, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (235, 225, 210), 2)

            # Footer caption
            cv2.rectangle(canvas, (0, height - 68), (width, height), (30, 28, 26), thickness=-1)
            cv2.putText(canvas, title, (18, height - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 245, 220), 2)
            cv2.putText(canvas, subtitle, (18, height - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 215, 210), 1)

            # Timestamp chip
            ts_text = format_timestamp(i / fps)
            cv2.putText(canvas, ts_text, (width - 78, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (120, 215, 255), 2)

            writer.write(canvas)
    finally:
        writer.release()

    logger.info("Generated demo cooking video at %s (%.1fs, %d frames)", out, duration_seconds, total_frames)
    return out
