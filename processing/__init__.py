"""Modular local video & audio processing package for Andaaz Se."""

from processing.audio_processor import (
    DEMO_TRANSCRIPTS,
    AudioProbeInfo,
    AudioProcessingOutput,
    AudioProcessorInterface,
    LocalMockAudioProcessor,
    parse_user_transcript,
)
from processing.video_processor import (
    ExtractedFrame,
    FrameExtractionConfig,
    VideoExtractionResult,
    VideoMetadata,
    VideoProcessor,
    VideoValidationError,
    generate_demo_cooking_video,
)

__all__ = [
    "AudioProbeInfo",
    "AudioProcessingOutput",
    "AudioProcessorInterface",
    "DEMO_TRANSCRIPTS",
    "ExtractedFrame",
    "FrameExtractionConfig",
    "LocalMockAudioProcessor",
    "VideoExtractionResult",
    "VideoMetadata",
    "VideoProcessor",
    "VideoValidationError",
    "generate_demo_cooking_video",
    "parse_user_transcript",
]
