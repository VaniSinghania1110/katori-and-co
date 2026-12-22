"""Simple local JSON cookbook storage service for Andaaz Se MVP."""

from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import List, Optional

from config.settings import get_settings
from models.schemas import StructuredRecipe
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class CookbookStorageService:
    """Atomic JSON file store for saving and retrieving structured recipes locally."""

    def __init__(self, file_path: Optional[Path] = None) -> None:
        settings = get_settings()
        self.file_path = Path(file_path) if file_path else settings.cookbook_file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def _read_raw_list(self) -> List[dict]:
        if not self.file_path.exists():
            return []
        try:
            content = self.file_path.read_text(encoding="utf-8").strip()
            if not content:
                return []
            data = json.loads(content)
            if isinstance(data, dict) and "recipes" in data and isinstance(data["recipes"], list):
                return data["recipes"]
            if isinstance(data, list):
                return data
            logger.warning("Unexpected JSON structure in %s; resetting read to empty list.", self.file_path)
            return []
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Failed reading cookbook file %s: %s", self.file_path, exc)
            return []

    def _write_raw_list(self, items: List[dict]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"recipes": items}, indent=2, ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.file_path.parent),
            prefix=".cookbook_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            for attempt in range(6):
                try:
                    os.replace(tmp_name, self.file_path)
                    return
                except PermissionError:
                    time.sleep(0.03 * (attempt + 1))
            self.file_path.write_text(payload, encoding="utf-8")
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def list_recipes(self) -> List[StructuredRecipe]:
        """Return all saved recipes, newest first."""
        raw_items = self._read_raw_list()
        recipes: List[StructuredRecipe] = []
        for item in raw_items:
            try:
                recipes.append(StructuredRecipe.model_validate(item))
            except Exception as exc:
                logger.warning("Skipping invalid recipe record in cookbook: %s", exc)
        recipes.sort(key=lambda r: r.created_at, reverse=True)
        return recipes

    def get_recipe(self, recipe_id: str) -> Optional[StructuredRecipe]:
        """Retrieve a single recipe by its recipe_id."""
        for recipe in self.list_recipes():
            if recipe.recipe_id == recipe_id:
                return recipe
        return None

    def save_recipe(self, recipe: StructuredRecipe) -> StructuredRecipe:
        """Insert or update a recipe in the local JSON cookbook."""
        raw_items = self._read_raw_list()
        serialized = recipe.model_dump(mode="json")
        updated = False
        for idx, item in enumerate(raw_items):
            if item.get("recipe_id") == recipe.recipe_id:
                raw_items[idx] = serialized
                updated = True
                break
        if not updated:
            raw_items.append(serialized)
        self._write_raw_list(raw_items)
        logger.info("%s recipe '%s' (%s) in local cookbook.", "Updated" if updated else "Saved", recipe.recipe_name, recipe.recipe_id)
        return recipe

    def delete_recipe(self, recipe_id: str) -> bool:
        """Delete a recipe by ID; return True if removed."""
        raw_items = self._read_raw_list()
        remaining = [item for item in raw_items if item.get("recipe_id") != recipe_id]
        if len(remaining) == len(raw_items):
            return False
        self._write_raw_list(remaining)
        logger.info("Deleted recipe %s from local cookbook.", recipe_id)
        return True

    def count(self) -> int:
        return len(self._read_raw_list())
