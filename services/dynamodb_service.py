"""Amazon DynamoDB single-table persistence service for Andaaz Se.

Stores BOTH structured recipe/cookbook records AND processing job statuses in
one low-cost ON_DEMAND (PAY_PER_REQUEST) table using single-table keys:
  - Partition key: `pk` (String)
      * Recipes: `RECIPE#<recipe_id>`
      * Jobs:    `JOB#<job_id>`
  - Sort key: `sk` (String)
      * Metadata record: `META`

IMPORTANT: This module NEVER creates or deletes DynamoDB tables automatically.
"""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Any, Dict, List, Optional

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from config.settings import Settings, get_settings
from models.schemas import StructuredRecipe
from services.aws_session import (
    DEFAULT_BOTO_CONFIG,
    AWSConfigurationError,
    AWSServiceError,
    build_boto_session,
    format_client_error,
)
from utils.logging_utils import get_logger

logger = get_logger(__name__)


def _to_dynamodb(value: Any) -> Any:
    """Recursively convert Python floats to Decimal for DynamoDB serialization."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamodb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamodb(v) for v in value]
    return value


def _from_dynamodb(value: Any) -> Any:
    """Recursively convert DynamoDB Decimals back to int/float for Pydantic."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamodb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamodb(v) for v in value]
    return value


class DynamoDBService:
    """Least-privilege wrapper around a single DynamoDB table for recipes & jobs."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        table_name: Optional[str] = None,
        session: Optional[boto3.Session] = None,
        dynamodb_resource=None,
    ) -> None:
        self.settings = settings or get_settings()
        self.table_name = (table_name or os.getenv("DYNAMODB_TABLE_NAME", "")).strip()
        self._session = session
        self._resource = dynamodb_resource

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.aws_region.strip() and self.table_name)

    def missing_config(self) -> List[str]:
        missing: List[str] = []
        if not self.settings.aws_region.strip():
            missing.append("AWS_REGION")
        if not self.table_name:
            missing.append("DYNAMODB_TABLE_NAME")
        return missing

    def _ensure_configured(self) -> None:
        missing = self.missing_config()
        if missing:
            raise AWSConfigurationError(
                f"DynamoDB is not configured. Missing in `.env`: {', '.join(missing)}."
            )

    def _get_resource(self):
        if self._resource is not None:
            return self._resource
        self._ensure_configured()
        session = self._session or build_boto_session(self.settings)
        self._resource = session.resource(
            "dynamodb",
            region_name=self.settings.aws_region,
            config=DEFAULT_BOTO_CONFIG,
        )
        return self._resource

    def _get_table(self):
        self._ensure_configured()
        return self._get_resource().Table(self.table_name)

    def check_table_access(self) -> Dict[str, object]:
        """Verify table exists and is reachable using free read-only `describe_table`."""
        missing = self.missing_config()
        if missing:
            return {
                "ok": False,
                "table_name": self.table_name or "(not set)",
                "region": self.settings.aws_region or "(not set)",
                "message": f"DynamoDB not configured. Missing: {', '.join(missing)}.",
            }
        try:
            table = self._get_table()
            status = table.table_status
            return {
                "ok": True,
                "table_name": self.table_name,
                "region": self.settings.aws_region,
                "table_status": status,
                "message": f"DynamoDB table '{self.table_name}' is reachable (status: {status}).",
            }
        except Exception as exc:
            return {
                "ok": False,
                "table_name": self.table_name,
                "region": self.settings.aws_region,
                "message": format_client_error(exc, "Amazon DynamoDB"),
            }

    # ── Recipes / Cookbook CRUD ──────────────────────────────────────────────

    def save_recipe(
        self,
        recipe: StructuredRecipe,
        user_id: str = "local-owner",
        transcript_text: Optional[str] = None,
        frame_metadata: Optional[List[Dict[str, Any]]] = None,
        processing_status: str = "COMPLETED",
    ) -> StructuredRecipe:
        """Store or update a full recipe record with metadata & transparency labels."""
        table = self._get_table()
        item: Dict[str, Any] = {
            "pk": f"RECIPE#{recipe.recipe_id}",
            "sk": "META",
            "entity_type": "RECIPE",
            "recipe_id": recipe.recipe_id,
            "user_id": user_id,
            "recipe_name": recipe.recipe_name,
            "processing_status": processing_status,
            "detected_languages": recipe.detected_languages,
            "source_video_s3_uri": recipe.source_video_s3_uri,
            "created_at": recipe.created_at,
            "owner_id": recipe.owner_id or "",
            "recipe_payload": recipe.model_dump(mode="json"),
        }
        if transcript_text is not None:
            item["transcript_excerpt"] = transcript_text[:4000]
        if frame_metadata is not None:
            item["frame_metadata"] = frame_metadata[:20]

        try:
            table.put_item(Item=_to_dynamodb(item))
            logger.info("Stored recipe '%s' (%s) in DynamoDB table %s", recipe.recipe_name, recipe.recipe_id, self.table_name)
            return recipe
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB save_recipe")) from exc

    def get_recipe(self, recipe_id: str) -> Optional[StructuredRecipe]:
        table = self._get_table()
        try:
            resp = table.get_item(Key={"pk": f"RECIPE#{recipe_id}", "sk": "META"})
            item = resp.get("Item")
            if not item or "recipe_payload" not in item:
                return None
            return StructuredRecipe.model_validate(_from_dynamodb(item["recipe_payload"]))
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB get_recipe")) from exc

    def list_recipes(self) -> List[StructuredRecipe]:
        table = self._get_table()
        try:
            resp = table.scan(FilterExpression=Attr("entity_type").eq("RECIPE"))
            items = resp.get("Items", [])
            recipes: List[StructuredRecipe] = []
            for item in items:
                payload = item.get("recipe_payload")
                if not payload:
                    continue
                try:
                    recipes.append(StructuredRecipe.model_validate(_from_dynamodb(payload)))
                except Exception as exc:
                    logger.warning("Skipping invalid DynamoDB recipe item: %s", exc)
            recipes.sort(key=lambda r: r.created_at, reverse=True)
            return recipes
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB list_recipes")) from exc

    def delete_recipe(self, recipe_id: str) -> bool:
        table = self._get_table()
        try:
            resp = table.delete_item(
                Key={"pk": f"RECIPE#{recipe_id}", "sk": "META"},
                ReturnValues="ALL_OLD",
            )
            return bool(resp.get("Attributes"))
        except ClientError as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB delete_recipe")) from exc

    def count_recipes(self) -> int:
        return len(self.list_recipes())

    # ── Processing Job Status Records ────────────────────────────────────────

    def save_job_status(self, job_payload: Dict[str, Any]) -> None:
        job_id = str(job_payload.get("job_id", ""))
        if not job_id:
            return
        table = self._get_table()
        # Keep item compact (store status, metadata, frame metadata — full recipe lives under RECIPE#id)
        item = {
            "pk": f"JOB#{job_id}",
            "sk": "META",
            "entity_type": "JOB",
            "job_id": job_id,
            "filename": job_payload.get("filename", ""),
            "mode": job_payload.get("mode", "mock"),
            "status": job_payload.get("status", "QUEUED"),
            "progress": job_payload.get("progress", 0.0),
            "stage_message": job_payload.get("stage_message", ""),
            "error_message": job_payload.get("error_message"),
            "recipe_id": job_payload.get("recipe_id"),
            "created_at": job_payload.get("created_at", ""),
            "updated_at": job_payload.get("updated_at", ""),
        }
        try:
            table.put_item(Item=_to_dynamodb(item))
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB save_job_status")) from exc

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        table = self._get_table()
        try:
            resp = table.get_item(Key={"pk": f"JOB#{job_id}", "sk": "META"})
            item = resp.get("Item")
            return _from_dynamodb(item) if item else None
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB get_job_status")) from exc

    # ── User Profile Records (Single-Table: USER#<email> / PROFILE) ──────────

    def save_user(self, user_record: Dict[str, Any]) -> None:
        email = str(user_record.get("email", "")).strip().lower()
        if not email:
            raise ValueError("User record requires an email.")
        table = self._get_table()
        item = {
            "pk": f"USER#{email}",
            "sk": "PROFILE",
            "entity_type": "USER",
            "user_id": str(user_record.get("user_id", email)),
            "email": email,
            "name": str(user_record.get("name", "")),
            "password_hash": str(user_record.get("password_hash", "")),
            "created_at": str(user_record.get("created_at", "")),
        }
        try:
            table.put_item(Item=_to_dynamodb(item))
            logger.info("Stored user profile '%s' in DynamoDB table %s", email, self.table_name)
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB save_user")) from exc

    def get_user(self, email: str) -> Optional[Dict[str, Any]]:
        cleaned = (email or "").strip().lower()
        if not cleaned:
            return None
        table = self._get_table()
        try:
            resp = table.get_item(Key={"pk": f"USER#{cleaned}", "sk": "PROFILE"})
            item = resp.get("Item")
            return _from_dynamodb(item) if item else None
        except Exception as exc:
            raise AWSServiceError(format_client_error(exc, "Amazon DynamoDB get_user")) from exc
