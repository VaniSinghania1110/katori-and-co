"""Hybrid cookbook storage preserving local JSON whenever DynamoDB is unavailable.

Storage modes reported cleanly to the API & UI:
- `local_json`: DynamoDB not configured; reads/writes `data/cookbook.json`.
- `hybrid_cloud`: DynamoDB configured & reachable; writes BOTH local JSON
  (instant backup, zero data loss) AND DynamoDB cloud table.
- `local_fallback`: DynamoDB configured, but cloud call failed (e.g., pending
  account verification); safely retains data in local JSON and records the reason.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from models.schemas import StructuredRecipe
from services.dynamodb_service import DynamoDBService
from services.storage_service import CookbookStorageService
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class HybridCookbookStorage:
    """Drop-in storage wrapper unifying local atomic JSON with optional DynamoDB."""

    def __init__(
        self,
        local_store: Optional[CookbookStorageService] = None,
        dynamo_service: Optional[DynamoDBService] = None,
    ) -> None:
        self.local_store = local_store or CookbookStorageService()
        self.dynamo_service = dynamo_service or DynamoDBService()
        self.last_cloud_error: Optional[str] = None

    @property
    def storage_mode(self) -> str:
        if not self.dynamo_service.is_configured:
            return "local_json"
        if self.last_cloud_error:
            return "local_fallback"
        return "hybrid_cloud"

    def status_summary(self) -> Dict[str, object]:
        return {
            "active_mode": self.storage_mode,
            "local_json_path": str(self.local_store.file_path),
            "local_recipe_count": self.local_store.count(),
            "dynamodb_configured": self.dynamo_service.is_configured,
            "dynamodb_table": self.dynamo_service.table_name or "(not set)",
            "dynamodb_missing": self.dynamo_service.missing_config(),
            "last_cloud_error": self.last_cloud_error,
        }

    def save_recipe(self, recipe: StructuredRecipe, **cloud_meta) -> StructuredRecipe:
        # Always persist locally first so data is never lost
        self.local_store.save_recipe(recipe)
        if self.dynamo_service.is_configured:
            try:
                self.dynamo_service.save_recipe(recipe, **cloud_meta)
                self.last_cloud_error = None
            except Exception as exc:
                self.last_cloud_error = str(exc)
                logger.warning("DynamoDB mirror save failed; kept locally in JSON: %s", exc)
        return recipe

    def list_recipes(self) -> List[StructuredRecipe]:
        if self.dynamo_service.is_configured:
            try:
                cloud_items = self.dynamo_service.list_recipes()
                self.last_cloud_error = None
                if cloud_items:
                    # Merge with any unsynced local-only records by recipe_id
                    merged = {r.recipe_id: r for r in self.local_store.list_recipes()}
                    for r in cloud_items:
                        merged[r.recipe_id] = r
                    result = list(merged.values())
                    result.sort(key=lambda r: r.created_at, reverse=True)
                    return result
            except Exception as exc:
                self.last_cloud_error = str(exc)
                logger.warning("DynamoDB list failed; falling back to local JSON: %s", exc)
        return self.local_store.list_recipes()

    def get_recipe(self, recipe_id: str) -> Optional[StructuredRecipe]:
        local = self.local_store.get_recipe(recipe_id)
        if local is not None:
            return local
        if self.dynamo_service.is_configured:
            try:
                cloud = self.dynamo_service.get_recipe(recipe_id)
                self.last_cloud_error = None
                return cloud
            except Exception as exc:
                self.last_cloud_error = str(exc)
                logger.warning("DynamoDB get failed; using local result: %s", exc)
        return None

    def delete_recipe(self, recipe_id: str) -> bool:
        deleted_local = self.local_store.delete_recipe(recipe_id)
        deleted_cloud = False
        if self.dynamo_service.is_configured:
            try:
                deleted_cloud = self.dynamo_service.delete_recipe(recipe_id)
                self.last_cloud_error = None
            except Exception as exc:
                self.last_cloud_error = str(exc)
                logger.warning("DynamoDB delete failed (local delete=%s): %s", deleted_local, exc)
        return deleted_local or deleted_cloud

    def count(self) -> int:
        return len(self.list_recipes())
