"""Strands Agents orchestrator for the Andaaz Intelligence Engine.

Uses `strands.Agent` + `strands.models.BedrockModel` with structured Pydantic
output (`StructuredRecipe`) and local grounding tools. Lazy-initialized so
importing or constructing this class NEVER makes any AWS network calls.
"""

from __future__ import annotations

import json
from typing import List, Optional

import boto3

from agents.prompts import AGENT_SYSTEM_PROMPT, build_recipe_user_prompt
from agents.tools import (
    audit_grounding_policy_tool,
    extract_approximate_cues_tool,
    summarize_visual_observations_tool,
)
from config.settings import Settings, get_settings
from models.schemas import FrameObservation, StructuredRecipe, TranscriptResult
from services.aws_session import (
    DEFAULT_BOTO_CONFIG,
    AWSConfigurationError,
    AWSServiceError,
    build_boto_session,
    format_client_error,
)
from services.mock_recipe_pipeline import RecipeGeneratorInterface
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class AndaazAgentOrchestrator(RecipeGeneratorInterface):
    """Strands Agent backed by Amazon Bedrock for grounded multi-step recipe synthesis."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        session: Optional[boto3.Session] = None,
        agent_factory=None,
    ) -> None:
        self.settings = settings or get_settings()
        self._session = session
        self._agent_factory = agent_factory  # injectable for local unit tests

    def _ensure_configured(self) -> None:
        missing = self.settings.missing_bedrock_config()
        if missing:
            raise AWSConfigurationError(
                f"Strands + Bedrock Agent is not configured. Missing in `.env`: {', '.join(missing)}. "
                "For ap-south-1 (Mumbai), set AWS_REGION=ap-south-1 and BEDROCK_MODEL_ID=apac.amazon.nova-lite-v1:0."
            )

    def _build_agent(self):
        if self._agent_factory is not None:
            return self._agent_factory()

        from strands import Agent
        from strands.models import BedrockModel

        self._ensure_configured()
        session = self._session or build_boto_session(self.settings)
        model = BedrockModel(
            boto_session=session,
            boto_client_config=DEFAULT_BOTO_CONFIG,
            region_name=self.settings.aws_region,
            model_id=self.settings.bedrock_model_id,
            temperature=0.2,
            max_tokens=3000,
        )
        return Agent(
            model=model,
            system_prompt=AGENT_SYSTEM_PROMPT,
            tools=[
                extract_approximate_cues_tool,
                summarize_visual_observations_tool,
                audit_grounding_policy_tool,
            ],
            structured_output_model=StructuredRecipe,
            callback_handler=None,
        )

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
        """Run the Strands Agent to produce a validated `StructuredRecipe`."""
        agent = self._build_agent()
        obs_payload = json.dumps(
            [obs.model_dump(mode="json") for obs in frame_observations],
            ensure_ascii=False,
        )
        base_prompt = build_recipe_user_prompt(
            transcript=transcript,
            frame_observations=frame_observations,
            source_video_filename=source_video_filename,
        )
        prompt = (
            f"{base_prompt}\n\n"
            "First use `extract_approximate_cues_tool` on the combined transcript text and "
            "`summarize_visual_observations_tool` on the frame observations JSON below before "
            "returning your final structured StructuredRecipe.\n\n"
            f"Raw Transcript Full Text:\n{transcript.full_text}\n\n"
            f"Frame Observations JSON:\n{obs_payload}"
        )

        try:
            result = agent(prompt)
            structured = getattr(result, "structured_output", None)
            if isinstance(structured, StructuredRecipe):
                recipe = structured
            elif isinstance(structured, dict):
                recipe = StructuredRecipe.model_validate(structured)
            else:
                raise ValueError(f"Strands Agent returned unexpected structured output type: {type(structured).__name__}")
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Strands Agent (Bedrock)")) from exc

        # Enforce authoritative metadata fields
        recipe = recipe.model_copy(
            update={
                "recipe_id": recipe_id,
                "source_video_filename": source_video_filename,
                "source_video_s3_uri": source_video_s3_uri,
                "detected_languages": transcript.detected_languages,
                "analysis_warnings": list(extra_warnings or []) + list(recipe.analysis_warnings),
            }
        )
        logger.info("Strands Agent synthesized recipe '%s' (%s)", recipe.recipe_name, recipe_id)
        return recipe
