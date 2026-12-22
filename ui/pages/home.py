"""Home / Dashboard page for Andaaz Se (Winter Hacks 2026)."""

from __future__ import annotations

import streamlit as st

from services.aws_session import inspect_local_aws_config
from services.cache_service import LocalCacheService
from services.mock_recipe_pipeline import LocalPipelineOrchestrator
from services.storage_service import CookbookStorageService
from ui.components import esc, render_hero, render_local_mode_banner, render_metric_strip


def _seed_demo_recipes(storage: CookbookStorageService) -> int:
    """Load 3 authentic family-recipe presets locally so judges can browse immediately."""
    orch = LocalPipelineOrchestrator(storage_service=storage)
    created = 0
    for preset_key in ("tadka_dal", "aloo_gobi", "masala_chai"):
        orch.run(
            video_path=None,
            video_filename=f"{preset_key}_demo.mp4",
            preset_key=preset_key,
            enable_visual_analysis=False,
            auto_save=True,
        )
        created += 1
    return created


def render_home_page() -> None:
    storage = CookbookStorageService()
    cache_stats = LocalCacheService().stats()
    recipes = storage.list_recipes()
    aws_report = inspect_local_aws_config()
    is_aws_mode = st.session_state.get("execution_mode", "mock") == "aws"

    render_hero(
        eyebrow="Winter Hacks 2026 · Preserving Culinary Heritage",
        title="Andaaz Se — Every Family Recipe Has a Story",
        subtitle=(
            "Transform grandmother's cooking videos into structured, beginner-friendly recipes while "
            "preserving authentic expressions like “thoda sa”, “andaaz se”, “ek chutki”, and “golden brown hone tak” — "
            "with crystal-clear separation between original evidence and AI suggestions."
        ),
    )

    if not is_aws_mode:
        render_local_mode_banner()

    # Primary CTA Row
    cta1, cta2, cta3 = st.columns([1.3, 1.3, 1.0], gap="medium")
    with cta1:
        if st.button("🎬 Upload & Analyze Cooking Video", type="primary", width="stretch"):
            st.session_state["active_page"] = "Upload & Analyze"
            st.rerun()
    with cta2:
        if st.button("🍲 Load 3 Sample Family Recipes", width="stretch"):
            with st.spinner("Creating local demo recipes..."):
                count = _seed_demo_recipes(storage)
            st.toast(f"Added {count} sample family recipes to My Cookbook!")
            st.rerun()
    with cta3:
        if st.button("📖 Open My Cookbook", width="stretch"):
            st.session_state["active_page"] = "My Cookbook"
            st.rerun()

    # Dashboard Stats
    total_steps = sum(len(r.steps) for r in recipes)
    total_approx = sum(sum(1 for i in r.ingredients if not i.quantity_specified) for r in recipes)
    total_audio = sum(len(r.transparency.from_audio) for r in recipes)

    render_metric_strip(
        [
            {"label": "Saved Recipes", "value": len(recipes), "sub": "Local cookbook JSON", "variant": ""},
            {"label": "Cooking Steps", "value": total_steps, "sub": f"{total_audio} audio-grounded", "variant": "audio"},
            {"label": "Andaaz Cues Kept", "value": total_approx, "sub": "Never fabricated", "variant": "video"},
            {"label": "Cached Entries", "value": cache_stats["entries"], "sub": f"{cache_stats['size_kb']} KB saved", "variant": "ai"},
            {
                "label": "Credit Guard",
                "value": "$25 Cap",
                "sub": "AWS READY" if (aws_report.config_ready and aws_report.credentials_found) else "Mock Safe Mode",
                "variant": "unk",
            },
        ]
    )

    # Three Pillars
    st.markdown("### Why Andaaz Se Is Different")
    p1, p2, p3 = st.columns(3, gap="medium")
    with p1:
        st.markdown(
            """
            <div class="original-box">
                <div class="panel-eyebrow audio">1 · Authentic Heritage Preserved</div>
                <div style="font-size:0.9rem;color:#1D3B27;line-height:1.5;">
                    Traditional Hindi, Hinglish, and English phrases like <em>“thoda sa”</em>,
                    <em>“ek chutki”</em>, and <em>“zarurat ke hisaab se”</em> stay verbatim —
                    we never force fake gram measurements.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with p2:
        st.markdown(
            """
            <div class="video-cue-box" style="margin-top:0;height:100%;">
                <div class="panel-eyebrow video">2 · Multimodal Transparency</div>
                <div style="font-size:0.9rem;color:#1E3F5E;line-height:1.5;">
                    Combines timestamped speech (<strong>Amazon Transcribe</strong>) with OpenCV
                    keyframes and <strong>Amazon Bedrock Vision</strong>, explicitly tagging every claim
                    as Audio, Video, AI-Inferred, or Unknown.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with p3:
        st.markdown(
            """
            <div class="ai-box">
                <div class="panel-eyebrow ai">3 · $25 Budget-Safe Cloud Design</div>
                <div style="font-size:0.9rem;color:#422357;line-height:1.5;">
                    Uses low-cost <strong>Amazon Nova Lite</strong>, frame deduplication, SHA-256 disk caching,
                    video duration caps, and automatic temp-video cleanup — zero idle EC2/RDS costs.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Pipeline Flow Strip
    st.markdown("### End-to-End Processing Pipeline")
    st.markdown(
        """
        <div class="andaaz-card-warm" style="font-size:0.86rem;line-height:1.7;text-align:center;">
            <strong>Upload Video</strong> &nbsp;→&nbsp;
            <span class="badge badge-video">OpenCV Keyframes</span> &nbsp;→&nbsp;
            <span class="badge badge-audio">S3 + Transcribe (hi-IN/en-IN)</span> &nbsp;→&nbsp;
            <span class="badge badge-video">Bedrock Vision</span> &nbsp;→&nbsp;
            <span class="badge badge-ai">Strands + Bedrock Synthesis</span> &nbsp;→&nbsp;
            <strong>Cookbook · PDF · JSON</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Recently Generated Recipes
    st.markdown("### Recently Generated Recipes")
    if not recipes:
        st.info(
            "No saved recipes yet! Click **Upload & Analyze Cooking Video** to test with your own clip or demo video, "
            "or click **Load 3 Sample Family Recipes** above."
        )
        return

    recent = recipes[:4]
    cols = st.columns(2, gap="medium")
    for idx, recipe in enumerate(recent):
        with cols[idx % 2]:
            approx_count = sum(1 for i in recipe.ingredients if not i.quantity_specified)
            langs = ", ".join(recipe.detected_languages) if recipe.detected_languages else "N/A"
            st.markdown(
                f"""
                <div class="cookbook-card">
                    <div style="font-family:'Fraunces',Georgia,serif;font-size:1.18rem;font-weight:700;color:#2B2118;">
                        {esc(recipe.recipe_name)}
                    </div>
                    <div style="font-size:0.83rem;color:#6B5B4B;margin:0.3rem 0 0.5rem 0;">
                        {esc((recipe.family_story or '')[:130])}
                    </div>
                    <div>
                        <span class="badge badge-audio">{len(recipe.steps)} steps</span>
                        <span class="badge badge-video">{len(recipe.ingredients)} ingredients</span>
                        <span class="badge badge-approx">{approx_count} andaaz</span>
                        <span class="badge badge-unk">{esc(langs)}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("📖 Open Recipe", key=f"home_open_{recipe.recipe_id}", width="stretch"):
                st.session_state["active_recipe"] = recipe
                st.session_state["active_page"] = "Recipe View"
                st.rerun()
