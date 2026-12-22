"""Amazon Bedrock service for grounded recipe synthesis & vision frame analysis.

Uses the Bedrock Runtime `converse()` API with model IDs read strictly from
`.env` (recommended for `ap-south-1` Mumbai: `apac.amazon.nova-lite-v1:0`).

Cost-optimization features:
- Request hashing cache prevents duplicate paid calls for identical inputs
- Token usage tracking & rough estimated USD cost readout
- Graceful JSON extraction and Pydantic schema validation
- Never hardcodes credentials, regions, or model IDs
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import boto3
from pydantic import BaseModel, Field

from agents.prompts import RECIPE_SYSTEM_PROMPT, VISION_SYSTEM_PROMPT, build_recipe_user_prompt
from config.settings import Settings, get_settings
from models.schemas import (
    EvidenceSource,
    FrameObservation,
    StructuredRecipe,
    TranscriptResult,
    TransparencyLedger,
)
from processing.video_processor import ExtractedFrame
from services.aws_session import (
    DEFAULT_BOTO_CONFIG,
    AWSConfigurationError,
    AWSServiceError,
    build_boto_session,
    format_client_error,
)
from services.cache_service import LocalCacheService, make_cache_key
from services.mock_recipe_pipeline import RecipeGeneratorInterface
from utils.helpers import format_timestamp
from utils.logging_utils import get_logger

logger = get_logger(__name__)

# Conservative approximate on-demand rates (USD per 1M tokens) for UI cost estimates.
# Users should always verify exact billing in the AWS Billing & Cost Management Console.
_APPROX_RATES_PER_1M: Dict[str, Tuple[float, float]] = {
    "nova-micro": (0.041, 0.164),
    "nova-lite": (0.071, 0.284),
    "nova-pro": (0.95, 3.80),
}


def estimate_token_cost_usd(model_id: str, input_tokens: int, output_tokens: int) -> float:
    """Return a rough USD estimate for Bedrock usage based on model family."""
    lower = (model_id or "").lower()
    in_rate, out_rate = (0.071, 0.284)  # default Nova Lite ap-south-1 ballpark
    for key, rates in _APPROX_RATES_PER_1M.items():
        if key in lower:
            in_rate, out_rate = rates
            break
    return round((input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate, 6)


def extract_json_object(raw_text: str) -> dict:
    """Extract a JSON object from model text (handles markdown code fences cleanly)."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Model returned an empty response.")

    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        return json.loads(fence.group(1))

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    return json.loads(text)


class BedrockUsageStats(BaseModel):
    """Cumulative token and approximate cost counter for a Bedrock session."""

    model_id: str = ""
    api_calls: int = 0
    cache_hits: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    notes: List[str] = Field(default_factory=list)


class BedrockService(RecipeGeneratorInterface):
    """Amazon Bedrock Converse wrapper with vision support, caching, and usage tracking."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        session: Optional[boto3.Session] = None,
        runtime_client=None,
        control_client=None,
        cache_service: Optional[LocalCacheService] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._session = session
        self._runtime = runtime_client
        self._control = control_client
        self._cache: Dict[str, dict] = {}
        self.cache_service = cache_service or LocalCacheService()
        self.usage = BedrockUsageStats(model_id=self.settings.bedrock_model_id)

    def _ensure_configured(self, require_vision: bool = False) -> str:
        missing = self.settings.missing_bedrock_config()
        if missing:
            raise AWSConfigurationError(
                f"Amazon Bedrock is not configured. Missing in `.env`: {', '.join(missing)}. "
                "For ap-south-1 (Mumbai), enable Nova Lite and set BEDROCK_MODEL_ID=apac.amazon.nova-lite-v1:0."
            )
        model_id = self.settings.effective_vision_model_id if require_vision else self.settings.bedrock_model_id
        if not model_id:
            raise AWSConfigurationError("BEDROCK_MODEL_ID (or BEDROCK_VISION_MODEL_ID) must be set in `.env`.")
        return model_id

    def _get_runtime(self):
        if self._runtime is not None:
            return self._runtime
        self._ensure_configured()
        session = self._session or build_boto_session(self.settings)
        self._runtime = session.client(
            "bedrock-runtime",
            region_name=self.settings.aws_region,
            config=DEFAULT_BOTO_CONFIG,
        )
        return self._runtime

    def _get_control(self):
        if self._control is not None:
            return self._control
        if not self.settings.aws_region:
            raise AWSConfigurationError("AWS_REGION must be configured in `.env`.")
        session = self._session or build_boto_session(self.settings)
        self._control = session.client(
            "bedrock",
            region_name=self.settings.aws_region,
            config=DEFAULT_BOTO_CONFIG,
        )
        return self._control

    def _record_usage(self, model_id: str, response: dict) -> None:
        usage = response.get("usage") or {}
        in_tok = int(usage.get("inputTokens", 0) or 0)
        out_tok = int(usage.get("outputTokens", 0) or 0)
        self.usage.model_id = model_id
        self.usage.api_calls += 1
        self.usage.input_tokens += in_tok
        self.usage.output_tokens += out_tok
        self.usage.estimated_cost_usd = round(
            self.usage.estimated_cost_usd + estimate_token_cost_usd(model_id, in_tok, out_tok),
            6,
        )

    def check_model_availability(self) -> Dict[str, object]:
        """Read-only check via `bedrock:ListInferenceProfiles` / `ListFoundationModels` (free)."""
        if not self.settings.aws_region:
            return {"ok": False, "message": "AWS_REGION is not configured."}
        try:
            client = self._get_control()
            profiles_resp = client.list_inference_profiles(maxResults=50)
            profile_ids = [
                str(p.get("inferenceProfileId", ""))
                for p in profiles_resp.get("inferenceProfileSummaries", [])
            ]
            target = self.settings.bedrock_model_id
            found = (target in profile_ids) if target else False
            return {
                "ok": True,
                "region": self.settings.aws_region,
                "configured_model": target or "(not set)",
                "configured_model_in_profiles": found,
                "available_inference_profiles_count": len(profile_ids),
                "sample_profiles": profile_ids[:10],
                "message": (
                    f"Found {len(profile_ids)} inference profile(s) in {self.settings.aws_region}."
                    if profile_ids
                    else f"Bedrock control plane reachable in {self.settings.aws_region}."
                ),
            }
        except Exception as exc:
            return {"ok": False, "message": format_client_error(exc, "Amazon Bedrock")}

    def analyze_frame(self, frame: ExtractedFrame, use_cache: bool = True) -> FrameObservation:
        """Analyze a single resized OpenCV JPEG keyframe using Bedrock multimodal Converse."""
        model_id = self._ensure_configured(require_vision=True)
        img_path = Path(frame.image_path)
        if not img_path.exists():
            raise FileNotFoundError(f"Keyframe image not found: {img_path}")

        img_bytes = img_path.read_bytes()
        cache_key = make_cache_key("vision", model_id, str(frame.frame_index), img_bytes)

        cached = self._cache.get(cache_key) or (self.cache_service.get(cache_key) if use_cache else None)
        if use_cache and cached is not None:
            self.usage.cache_hits += 1
            data = cached
            self._cache[cache_key] = data
        else:
            prompt = (
                f"Analyze this single cooking video keyframe captured at timestamp "
                f"{format_timestamp(frame.timestamp_seconds)} ({frame.timestamp_seconds:.1f}s). "
                "Return ONLY valid JSON with keys: "
                "visible_ingredients (list[str]), cooking_actions (list[str]), "
                "color_and_texture_cues (list[str]), utensils_or_heat_cues (list[str]), "
                "uncertainty_notes (list[str]), raw_summary (str). "
                "Never guess ingredients or quantities that are not clearly visible."
            )
            client = self._get_runtime()
            try:
                response = client.converse(
                    modelId=model_id,
                    system=[{"text": VISION_SYSTEM_PROMPT}],
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"image": {"format": "jpeg", "source": {"bytes": img_bytes}}},
                                {"text": prompt},
                            ],
                        }
                    ],
                    inferenceConfig={"maxTokens": 512, "temperature": 0.1},
                )
                self._record_usage(model_id, response)
                content_blocks = response.get("output", {}).get("message", {}).get("content", [])
                text = "\n".join(str(b.get("text", "")) for b in content_blocks if "text" in b)
                data = extract_json_object(text)
                self._cache[cache_key] = data
                self.cache_service.set(cache_key, data)
            except Exception as exc:
                raise AWSServiceError(format_client_error(exc, "Amazon Bedrock Vision")) from exc

        return FrameObservation(
            frame_index=frame.frame_index,
            timestamp_seconds=frame.timestamp_seconds,
            image_path=frame.image_path,
            visible_ingredients=[str(x) for x in data.get("visible_ingredients", [])],
            cooking_actions=[str(x) for x in data.get("cooking_actions", [])],
            color_and_texture_cues=[str(x) for x in data.get("color_and_texture_cues", [])],
            utensils_or_heat_cues=[str(x) for x in data.get("utensils_or_heat_cues", [])],
            uncertainty_notes=[str(x) for x in data.get("uncertainty_notes", [])],
            raw_summary=str(data.get("raw_summary", "")),
        )

    def analyze_frames(
        self,
        frames: List[ExtractedFrame],
        max_frames: Optional[int] = None,
    ) -> Tuple[List[FrameObservation], List[str]]:
        """Analyze up to `max_frames` OpenCV keyframes safely; collect non-fatal warnings."""
        cap = max_frames if max_frames is not None else self.settings.max_extracted_frames
        selected = frames[: max(0, cap)]
        observations: List[FrameObservation] = []
        warnings: List[str] = []

        for frame in selected:
            try:
                observations.append(self.analyze_frame(frame))
            except Exception as exc:
                warn = f"Vision analysis skipped for frame @{format_timestamp(frame.timestamp_seconds)}: {exc}"
                logger.warning(warn)
                warnings.append(warn)
        return observations, warnings

    def generate(
        self,
        transcript: TranscriptResult,
        frame_observations: List[FrameObservation],
        recipe_id: str,
        source_video_filename: Optional[str] = None,
        preset_key: Optional[str] = None,
        is_mock_transcript: bool = False,
        extra_warnings: Optional[List[str]] = None,
        source_video_s3_uri: Optional[str] = None,
    ) -> StructuredRecipe:
        """Synthesize a grounded `StructuredRecipe` via Bedrock Converse API."""
        model_id = self._ensure_configured(require_vision=False)
        user_prompt = build_recipe_user_prompt(
            transcript=transcript,
            frame_observations=frame_observations,
            source_video_filename=source_video_filename,
        )
        cache_key = make_cache_key("recipe", model_id, user_prompt)

        cached = self._cache.get(cache_key) or self.cache_service.get(cache_key)
        if cached is not None:
            self.usage.cache_hits += 1
            raw_data = dict(cached)
            self._cache[cache_key] = dict(cached)
        else:
            client = self._get_runtime()
            try:
                response = client.converse(
                    modelId=model_id,
                    system=[{"text": RECIPE_SYSTEM_PROMPT}],
                    messages=[{"role": "user", "content": [{"text": user_prompt}]}],
                    inferenceConfig={"maxTokens": 3000, "temperature": 0.2},
                )
                self._record_usage(model_id, response)
                content_blocks = response.get("output", {}).get("message", {}).get("content", [])
                text = "\n".join(str(b.get("text", "")) for b in content_blocks if "text" in b)
                raw_data = extract_json_object(text)
                self._cache[cache_key] = dict(raw_data)
                self.cache_service.set(cache_key, dict(raw_data))
            except Exception as exc:
                raise AWSServiceError(format_client_error(exc, "Amazon Bedrock Recipe")) from exc

        # Enforce server-side metadata & schema validity
        raw_data["recipe_id"] = recipe_id
        raw_data["source_video_filename"] = source_video_filename
        raw_data["source_video_s3_uri"] = source_video_s3_uri
        raw_data["detected_languages"] = transcript.detected_languages
        warnings = list(extra_warnings or [])
        warnings.extend(str(w) for w in raw_data.get("analysis_warnings", []) if w)
        raw_data["analysis_warnings"] = warnings
        raw_data.setdefault("transparency", TransparencyLedger().model_dump())

        recipe = StructuredRecipe.model_validate(raw_data)
        return recipe
