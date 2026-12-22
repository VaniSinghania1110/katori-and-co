"""Local Family Cookbook browser page with search, filters, PDF & JSON export."""

from __future__ import annotations

import json

import streamlit as st

from services.storage_service import CookbookStorageService
from ui.components import esc, render_hero
from utils.pdf_export import generate_recipe_pdf_bytes


@st.cache_data(show_spinner=False)
def _cached_pdf_bytes(recipe_json: str) -> bytes:
    from models.schemas import StructuredRecipe

    return generate_recipe_pdf_bytes(StructuredRecipe.model_validate_json(recipe_json))


def render_cookbook_page() -> None:
    render_hero(
        eyebrow="Local JSON Persistence · data/cookbook.json",
        title="My Cookbook",
        subtitle=(
            "Search, filter, open, export (PDF or JSON), or manage family recipes saved locally "
            "with full audio/video transparency and preserved approximate expressions."
        ),
    )

    storage = CookbookStorageService()
    recipes = storage.list_recipes()

    if not recipes:
        st.info("Your local cookbook is empty right now. Analyze a cooking video or load sample recipes from Home!")
        c1, c2 = st.columns(2)
        if c1.button("🎬 Upload & Analyze", type="primary"):
            st.session_state["active_page"] = "Upload & Analyze"
            st.rerun()
        if c2.button("🏠 Go to Home Dashboard"):
            st.session_state["active_page"] = "Home"
            st.rerun()
        return

    all_langs = sorted({lang for r in recipes for lang in r.detected_languages})
    f1, f2, f3 = st.columns([2.0, 1.1, 1.0], gap="medium")
    search = f1.text_input("Search saved recipes", placeholder="Recipe name, ingredient, or filename...")
    lang_filter = f2.selectbox("Language filter", options=["All"] + all_langs)
    only_andaaz = f3.checkbox("Only with andaaz cues", value=False)

    filtered = recipes
    if search.strip():
        q = search.strip().lower()
        filtered = [
            r for r in filtered
            if q in r.recipe_name.lower()
            or q in (r.source_video_filename or "").lower()
            or any(q in i.name.lower() for i in r.ingredients)
        ]
    if lang_filter != "All":
        filtered = [r for r in filtered if lang_filter in r.detected_languages]
    if only_andaaz:
        filtered = [r for r in filtered if any(not i.quantity_specified for i in r.ingredients)]

    st.caption(f"Showing **{len(filtered)}** of **{len(recipes)}** saved recipe(s).")

    cols = st.columns(2, gap="medium")
    for idx, recipe in enumerate(filtered):
        with cols[idx % 2]:
            langs = ", ".join(recipe.detected_languages) if recipe.detected_languages else "N/A"
            approx_count = sum(1 for i in recipe.ingredients if not i.quantity_specified)
            st.markdown(
                f"""
                <div class="cookbook-card">
                    <div style="font-family:'Fraunces',Georgia,serif;font-size:1.25rem;font-weight:700;color:#2B2118;">
                        {esc(recipe.recipe_name)}
                    </div>
                    <div style="font-size:0.84rem;color:#6B5B4B;margin:0.35rem 0 0.6rem 0;line-height:1.45;">
                        {esc((recipe.family_story or '')[:160])}
                    </div>
                    <div>
                        <span class="badge badge-audio">{len(recipe.steps)} steps</span>
                        <span class="badge badge-video">{len(recipe.ingredients)} ingredients</span>
                        <span class="badge badge-approx">{approx_count} andaaz</span>
                        <span class="badge badge-unk">{esc(langs)}</span>
                    </div>
                    <div style="font-size:0.74rem;color:#8A7967;margin-top:0.5rem;">
                        ID: <code>{esc(recipe.recipe_id)}</code> · File: <code>{esc(recipe.source_video_filename or 'preset')}</code>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            b1, b2, b3, b4 = st.columns([1.2, 0.8, 0.8, 0.75])
            if b1.button("📖 Open", key=f"open_{recipe.recipe_id}", type="primary", width="stretch"):
                st.session_state["active_recipe"] = recipe
                st.session_state["active_page"] = "Recipe View"
                st.rerun()
            b2.download_button(
                "📄 PDF",
                data=_cached_pdf_bytes(recipe.model_dump_json()),
                file_name=f"{recipe.recipe_id}.pdf",
                mime="application/pdf",
                key=f"pdf_{recipe.recipe_id}",
                width="stretch",
            )
            b3.download_button(
                "⬇️ JSON",
                data=json.dumps(recipe.model_dump(mode="json"), indent=2, ensure_ascii=False),
                file_name=f"{recipe.recipe_id}.json",
                mime="application/json",
                key=f"dl_{recipe.recipe_id}",
                width="stretch",
            )
            if b4.button("🗑️", key=f"del_{recipe.recipe_id}", help="Delete recipe", width="stretch"):
                storage.delete_recipe(recipe.recipe_id)
                active = st.session_state.get("active_recipe")
                if active and active.recipe_id == recipe.recipe_id:
                    st.session_state["active_recipe"] = None
                st.toast(f"Deleted '{recipe.recipe_name}'.")
                st.rerun()
