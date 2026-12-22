"""Grounding & anti-hallucination prompts for Andaaz Se (Bedrock + Strands Agents)."""

from __future__ import annotations

import json
from typing import List, Optional

from models.schemas import FrameObservation, TranscriptResult
from utils.helpers import format_timestamp

VISION_SYSTEM_PROMPT = """You are the visual-evidence analyst for Andaaz Se, a family cooking preservation assistant.
Your job is to inspect a SINGLE cooking video keyframe strictly and conservatively.

Rules:
1. Report ONLY what is clearly visible in this image.
2. NEVER invent hidden ingredients, spice names, exact weights, temperatures, or cooking times.
3. Describe concrete visual cues: color shifts, browning, oil shimmer, foaming, bubbling, steam, texture, cut size, pan/cooker type.
4. Put anything ambiguous or obscured inside `uncertainty_notes`.
5. Output ONLY valid JSON matching the requested keys. No prose outside JSON.
"""

RECIPE_SYSTEM_PROMPT = """You are the Andaaz Intelligence Engine for Andaaz Se ("Every family recipe has a story").
Transform timestamped cooking video transcripts (Hindi, Hinglish, or English) and optional visual frame observations into a strictly grounded JSON recipe.

NON-NEGOTIABLE GROUNDING RULES:
1. PRESERVE traditional approximate expressions verbatim: "thoda sa", "andaaz se", "swaad anusaar", "chutki bhar", "mutthi bhar", "dhimi aanch", "jab tak colour change na ho", etc.
2. NEVER fabricate exact measurements, temperatures, or clock durations that are absent from the audio or video evidence.
   - If missing, set `quantity_specified` to false and `duration_note` / `preparation_time` / `cooking_time` to "Not specified in the original video."
3. STRICTLY SEPARATE evidence from AI inference:
   - `original_instruction`: exact/preserved speaker wording from transcript.
   - `instruction`: concise step grounded strictly in audio/video evidence.
   - `beginner_explanation`: helpful AI-inferred explanation (ALWAYS set `contains_ai_inference: true` when provided).
   - `common_mistakes` and `beginner_explanations`: clearly labeled AI guidance for beginners.
   - `grandmas_special_tips`: ONLY tips grounded in what the speaker actually said or demonstrated.
4. Build the 4-way `transparency` ledger thoroughly:
   - `from_audio`: claims directly backed by spoken transcript segments (include `timestamp_seconds` & `evidence_excerpt`).
   - `from_video`: claims directly observed in OpenCV/Bedrock frame observations.
   - `ai_inferred`: every beginner explanation, technique interpretation, or inferred pitfall.
   - `unknown`: every missing quantity, unspecified heat level, missing timing, or ambiguous visual detail.
5. Allowed `source` / `source_tags` values: "audio", "video", "ai_inferred", "unknown".
6. Output ONLY valid JSON matching the StructuredRecipe schema. No markdown commentary outside the JSON.
"""

AGENT_SYSTEM_PROMPT = """You are the Andaaz Se Strands Agent orchestrator.
Use your tools to inspect the timestamped transcript for approximate Hindi/Hinglish/English cooking cues, summarize any visual frame observations, and audit transparency coverage before producing the final `StructuredRecipe`.

Follow every grounding rule:
- Preserve exact spoken wording ("thoda sa", "andaaz se", "jab tak colour change na ho").
- Never invent missing quantities or cooking durations.
- Clearly separate original speaker evidence (`audio`, `video`) from helpful beginner suggestions (`ai_inferred`) and unstated details (`unknown`).
"""


def build_recipe_user_prompt(
    transcript: TranscriptResult,
    frame_observations: List[FrameObservation],
    source_video_filename: Optional[str] = None,
) -> str:
    """Build a compact, structured user prompt combining audio and visual evidence."""
    seg_lines = []
    for idx, seg in enumerate(transcript.segments, start=1):
        approx = f" | approx_phrases={seg.approximate_phrases}" if seg.approximate_phrases else ""
        lang = f" [{seg.language_code}]" if seg.language_code else ""
        seg_lines.append(
            f"{idx}. [{format_timestamp(seg.start_time)}-{format_timestamp(seg.end_time)}]{lang} "
            f"({seg.start_time:.1f}s){approx}: {seg.text}"
        )

    obs_lines = []
    for obs in frame_observations:
        parts = []
        if obs.visible_ingredients:
            parts.append(f"visible_ingredients={obs.visible_ingredients}")
        if obs.cooking_actions:
            parts.append(f"actions={obs.cooking_actions}")
        if obs.color_and_texture_cues:
            parts.append(f"cues={obs.color_and_texture_cues}")
        if obs.utensils_or_heat_cues:
            parts.append(f"heat_or_utensils={obs.utensils_or_heat_cues}")
        if obs.uncertainty_notes:
            parts.append(f"uncertain={obs.uncertainty_notes}")
        obs_lines.append(
            f"- Frame #{obs.frame_index} @ {format_timestamp(obs.timestamp_seconds)} ({obs.timestamp_seconds:.1f}s): "
            + ("; ".join(parts) if parts else obs.raw_summary)
        )

    schema_hint = {
        "recipe_name": "string",
        "family_story": "string or null",
        "ingredients": [
            {
                "name": "string",
                "original_expression": "verbatim phrase or null",
                "approximate_quantity": "plain text or null (never fabricate exact numbers)",
                "quantity_specified": "bool",
                "source": "audio | video | ai_inferred | unknown",
                "notes": "string",
            }
        ],
        "preparation_time": "Not specified in the original video.",
        "cooking_time": "Not specified in the original video.",
        "steps": [
            {
                "step_number": 1,
                "original_instruction": "verbatim spoken line",
                "instruction": "grounded step",
                "duration_note": "Not specified in the original video. (or spoken timing)",
                "visual_indicators": ["string"],
                "beginner_explanation": "AI-inferred beginner guidance",
                "source_tags": ["audio", "video", "ai_inferred"],
                "source_timestamps": [0.0],
                "contains_ai_inference": True,
            }
        ],
        "visual_cooking_indicators": ["string"],
        "grandmas_special_tips": ["only spoken tips"],
        "common_mistakes": ["AI-inferred beginner mistakes"],
        "beginner_explanations": ["AI-inferred beginner notes"],
        "transparency": {
            "from_audio": [{"claim": "str", "source": "audio", "timestamp_seconds": 0.0, "evidence_excerpt": "str"}],
            "from_video": [{"claim": "str", "source": "video", "timestamp_seconds": 0.0, "evidence_excerpt": "str"}],
            "ai_inferred": [{"claim": "str", "source": "ai_inferred", "timestamp_seconds": None, "evidence_excerpt": "str"}],
            "unknown": [{"claim": "str", "source": "unknown", "timestamp_seconds": None, "evidence_excerpt": "str"}],
        },
        "analysis_warnings": ["string"],
    }

    transcript_block = "\n".join(seg_lines) if seg_lines else "(No timestamped segments available.)"
    visual_block = "\n".join(obs_lines) if obs_lines else "(No visual frame observations provided.)"

    return (
        f"Source Video Filename: {source_video_filename or 'unknown'}\n"
        f"Detected Languages: {transcript.detected_languages}\n\n"
        f"=== AUDIO TRANSCRIPT SEGMENTS ===\n{transcript_block}\n\n"
        f"=== VISUAL FRAME OBSERVATIONS ===\n{visual_block}\n\n"
        f"=== TARGET JSON STRUCTURE ===\n{json.dumps(schema_hint, indent=2)}\n\n"
        "Generate the complete grounded StructuredRecipe JSON now."
    )
