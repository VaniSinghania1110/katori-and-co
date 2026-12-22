"""Strands Agent tools for evidence parsing, cue detection, and grounding checks."""

from __future__ import annotations

import json
from typing import List

from strands import tool

from utils.helpers import detect_approximate_expressions, format_timestamp


@tool
def extract_approximate_cues_tool(transcript_text: str) -> str:
    """Detect traditional Hindi/Hinglish/English approximate cooking phrases in text.

    Args:
        transcript_text: Raw spoken cooking instruction text.

    Returns:
        JSON string containing detected approximate phrases and grounding reminder.
    """
    phrases = detect_approximate_expressions(transcript_text or "")
    return json.dumps(
        {
            "approximate_phrases": phrases,
            "count": len(phrases),
            "guidance": (
                "Preserve these expressions verbatim. Do NOT convert them into invented "
                "gram, tablespoon, temperature, or minute values."
            ),
        },
        ensure_ascii=False,
    )


@tool
def summarize_visual_observations_tool(observations_json: str) -> str:
    """Format extracted video frame observations into a chronological evidence summary.

    Args:
        observations_json: JSON list of FrameObservation dictionaries.

    Returns:
        Chronological summary highlighting observed cues and uncertainties.
    """
    try:
        items = json.loads(observations_json or "[]")
    except json.JSONDecodeError as exc:
        return json.dumps({"error": f"Invalid observations JSON: {exc}"})

    summary_lines: List[str] = []
    for item in items if isinstance(items, list) else []:
        ts = float(item.get("timestamp_seconds", 0.0) or 0.0)
        raw = item.get("raw_summary", "")
        ingredients = item.get("visible_ingredients") or []
        cues = item.get("color_and_texture_cues") or []
        uncertain = item.get("uncertainty_notes") or []
        summary_lines.append(
            f"[{format_timestamp(ts)}] ingredients={ingredients} | cues={cues} | uncertain={uncertain} | {raw}"
        )

    return "\n".join(summary_lines) if summary_lines else "No visual frame observations supplied."


@tool
def audit_grounding_policy_tool(recipe_json: str) -> str:
    """Check whether a draft recipe keeps unknown quantities honest and separates AI notes.

    Args:
        recipe_json: Draft StructuredRecipe JSON string.

    Returns:
        JSON audit report listing any missing provenance or separation warnings.
    """
    try:
        data = json.loads(recipe_json or "{}")
    except json.JSONDecodeError as exc:
        return json.dumps({"ok": False, "error": f"Invalid recipe JSON: {exc}"})

    warnings: List[str] = []
    steps = data.get("steps") or []
    for step in steps:
        if step.get("beginner_explanation") and not step.get("contains_ai_inference"):
            warnings.append(
                f"Step {step.get('step_number')} has a beginner_explanation but contains_ai_inference is False."
            )
        if not step.get("source_tags"):
            warnings.append(f"Step {step.get('step_number')} is missing source_tags.")

    transparency = data.get("transparency") or {}
    if not transparency.get("from_audio"):
        warnings.append("Transparency ledger has no `from_audio` entries.")

    return json.dumps(
        {
            "ok": len(warnings) == 0,
            "warnings": warnings,
            "ledger_counts": {
                "from_audio": len(transparency.get("from_audio") or []),
                "from_video": len(transparency.get("from_video") or []),
                "ai_inferred": len(transparency.get("ai_inferred") or []),
                "unknown": len(transparency.get("unknown") or []),
            },
        },
        ensure_ascii=False,
    )
