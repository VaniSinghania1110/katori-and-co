"""Recipe CRUD, filtering, demo seeding, and PDF/JSON export routes."""

from __future__ import annotations

import json
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from backend.dependencies import get_local_orchestrator, get_storage
from backend.routers.auth import get_optional_user
from backend.schemas import DeleteResponse, RecipeUpdatePayload, SeedDemoResponse
from models.schemas import IngredientItem, RecipeStep, StructuredRecipe
from processing.audio_processor import DEMO_TRANSCRIPTS
from services.translation_service import (
    RecipeTranslationService,
    TargetLanguage,
    TranslatedRecipeView,
)
from utils.pdf_export import generate_recipe_pdf_bytes


class TranslateRecipeRequest(BaseModel):
    target_language: TargetLanguage = "original"
    allow_live_bedrock: bool = False

router = APIRouter(prefix="/api", tags=["recipes"])


@router.get("/demo/presets")
def list_demo_presets() -> List[dict]:
    """Return built-in Hinglish family-recipe mock transcripts."""
    presets = []
    for key, data in DEMO_TRANSCRIPTS.items():
        presets.append(
            {
                "key": key,
                "title": data["title"],
                "languages": data["languages"],
                "lines": data["lines"],
            }
        )
    return presets


@router.post("/demo/seed", response_model=SeedDemoResponse)
def seed_demo_recipes() -> SeedDemoResponse:
    """Create the 3 authentic sample family recipes locally (zero AWS calls)."""
    orch = get_local_orchestrator()
    created: List[StructuredRecipe] = []
    for preset_key in ("tadka_dal", "aloo_gobi", "masala_chai"):
        res = orch.run(
            video_path=None,
            video_filename=f"{preset_key}_demo.mp4",
            preset_key=preset_key,
            enable_visual_analysis=False,
            auto_save=True,
        )
        created.append(res.recipe)
    return SeedDemoResponse(created=len(created), recipes=created)


@router.get("/recipes", response_model=List[StructuredRecipe])
def list_recipes(
    request: Request,
    q: Optional[str] = Query(default=None, description="Search by recipe name, ingredient, or filename."),
    lang: Optional[str] = Query(default=None, description="Filter by language code (e.g., hi-IN)."),
    only_andaaz: bool = Query(default=False, description="Keep only recipes with approximate quantities."),
) -> List[StructuredRecipe]:
    recipes = get_storage().list_recipes()
    user = get_optional_user(request)
    if user is not None:
        # Signed-in user sees their own personal recipe book
        recipes = [r for r in recipes if r.owner_id == user.email]
    else:
        # Guests see only unowned/public recipes (never someone else's private cookbook)
        recipes = [r for r in recipes if not r.owner_id]
    if q and q.strip():
        needle = q.strip().lower()
        recipes = [
            r
            for r in recipes
            if needle in r.recipe_name.lower()
            or needle in (r.source_video_filename or "").lower()
            or any(needle in i.name.lower() for i in r.ingredients)
        ]
    if lang and lang.strip() and lang.strip().lower() != "all":
        target_lang = lang.strip()
        recipes = [r for r in recipes if target_lang in r.detected_languages]
    if only_andaaz:
        recipes = [r for r in recipes if any(not i.quantity_specified for i in r.ingredients)]
    return recipes


@router.get("/recipes/{recipe_id}", response_model=StructuredRecipe)
def get_recipe(recipe_id: str) -> StructuredRecipe:
    recipe = get_storage().get_recipe(recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=f"Recipe '{recipe_id}' not found.")
    return recipe


@router.put("/recipes/{recipe_id}", response_model=StructuredRecipe)
def update_recipe(recipe_id: str, payload: RecipeUpdatePayload, request: Request) -> StructuredRecipe:
    storage = get_storage()
    existing = storage.get_recipe(recipe_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Recipe '{recipe_id}' not found.")
    user = get_optional_user(request)
    if existing.owner_id and (user is None or user.email != existing.owner_id):
        raise HTTPException(status_code=403, detail="You can only edit recipes in your own cookbook.")

    updates: dict = {}
    if payload.recipe_name is not None and payload.recipe_name.strip():
        updates["recipe_name"] = payload.recipe_name.strip()
    if payload.family_story is not None:
        updates["family_story"] = payload.family_story.strip() or None
    if payload.preparation_time is not None and payload.preparation_time.strip():
        updates["preparation_time"] = payload.preparation_time.strip()
    if payload.cooking_time is not None and payload.cooking_time.strip():
        updates["cooking_time"] = payload.cooking_time.strip()
    if payload.grandmas_special_tips is not None:
        updates["grandmas_special_tips"] = [t.strip() for t in payload.grandmas_special_tips if t and t.strip()]
    if payload.ingredients is not None:
        updates["ingredients"] = [IngredientItem.model_validate(item) for item in payload.ingredients]
    if payload.steps is not None:
        parsed_steps: List[RecipeStep] = []
        for idx, item in enumerate(payload.steps, start=1):
            step_data = dict(item)
            step_data.setdefault("step_number", idx)
            step = RecipeStep.model_validate(step_data)
            if step.beginner_explanation and not step.contains_ai_inference:
                step = step.model_copy(update={"contains_ai_inference": True})
            parsed_steps.append(step)
        updates["steps"] = parsed_steps

    updated = existing.model_copy(update=updates)
    storage.save_recipe(updated)
    return updated


@router.delete("/recipes/{recipe_id}", response_model=DeleteResponse)
def delete_recipe(recipe_id: str, request: Request) -> DeleteResponse:
    storage = get_storage()
    existing = storage.get_recipe(recipe_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Recipe '{recipe_id}' not found.")
    user = get_optional_user(request)
    if existing.owner_id and (user is None or user.email != existing.owner_id):
        raise HTTPException(status_code=403, detail="You can only delete recipes in your own cookbook.")
    deleted = storage.delete_recipe(recipe_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Recipe '{recipe_id}' not found.")
    return DeleteResponse(deleted=True, recipe_id=recipe_id)


@router.get("/recipes/{recipe_id}/export/pdf")
def export_recipe_pdf(recipe_id: str) -> Response:
    recipe = get_storage().get_recipe(recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=f"Recipe '{recipe_id}' not found.")
    pdf_bytes = generate_recipe_pdf_bytes(recipe)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{recipe.recipe_id}.pdf"'},
    )


@router.get("/recipes/{recipe_id}/export/json")
def export_recipe_json(recipe_id: str) -> Response:
    recipe = get_storage().get_recipe(recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=f"Recipe '{recipe_id}' not found.")
    body = json.dumps(recipe.model_dump(mode="json"), indent=2, ensure_ascii=False).encode("utf-8")
    return Response(
        content=body,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{recipe.recipe_id}.json"'},
    )


@router.post("/recipes/{recipe_id}/translate", response_model=TranslatedRecipeView)
def translate_recipe(recipe_id: str, payload: TranslateRecipeRequest) -> TranslatedRecipeView:
    """Return recipe view in `hi`, `en`, `hinglish`, or verbatim `original`.

    Never overwrites original spoken evidence or substitutes fake AI translations.
    """
    recipe = get_storage().get_recipe(recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=f"Recipe '{recipe_id}' not found.")
    return RecipeTranslationService().translate(
        recipe=recipe,
        target_language=payload.target_language,
        allow_live_bedrock=payload.allow_live_bedrock,
    )
