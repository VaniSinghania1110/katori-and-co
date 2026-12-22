"""Structured Recipe Studio page showcasing clear Original vs AI separation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import streamlit as st

from models.schemas import (
    EvidenceSource,
    FrameObservation,
    RecipeStep,
    StructuredRecipe,
)
from services.mock_recipe_pipeline import LocalPipelineResult
from services.storage_service import CookbookStorageService
from ui.components import (
    esc,
    highlight_approximate_phrases_html,
    render_hero,
    render_ledger_list,
    render_metric_strip,
    source_badge_html,
    timestamp_badge_html,
)
from utils.helpers import detect_approximate_expressions, format_timestamp
from utils.pdf_export import generate_recipe_pdf_bytes


def _find_closest_frame(step: RecipeStep, observations: List[FrameObservation]) -> Optional[FrameObservation]:
    if not observations or not step.source_timestamps:
        return None
    target = step.source_timestamps[0]
    closest = min(observations, key=lambda o: abs(o.timestamp_seconds - target))
    if abs(closest.timestamp_seconds - target) <= 25.0 or len(observations) <= 10:
        return closest
    return None


def _render_step_card(
    step: RecipeStep,
    observations: List[FrameObservation],
    view_mode: str,
) -> None:
    approx_phrases = detect_approximate_expressions(step.original_instruction or step.instruction)
    ts_badges = " ".join(timestamp_badge_html(t) for t in step.source_timestamps[:2])
    source_badges = " ".join(
        source_badge_html(tag)
        for tag in step.source_tags
        if not (view_mode == "Original Evidence Only" and tag == EvidenceSource.AI_INFERRED)
    )

    with st.container(border=True):
        st.markdown(
            f"""
            <div class="step-header-bar">
                <span class="step-title">Step {step.step_number}</span>
                <div>{ts_badges} {source_badges}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Render strict separation based on selected transparency view mode
        if view_mode == "Original Evidence Only":
            original_html = highlight_approximate_phrases_html(
                step.original_instruction or step.instruction,
                approx_phrases,
            )
            approx_pill_html = "".join(
                f'<span class="badge badge-approx">Approximate: {esc(p)}</span>' for p in approx_phrases
            )
            st.markdown(
                f"""
                <div class="original-box">
                    <div class="panel-eyebrow audio">🎙️ Original Spoken Instruction (Verbatim)</div>
                    <div style="font-size:0.98rem;line-height:1.5;color:#1D3B27;">{original_html}</div>
                    <div style="margin-top:0.45rem;font-size:0.8rem;color:#355E42;">
                        <strong>Duration:</strong> {esc(step.duration_note)}
                    </div>
                    <div style="margin-top:0.35rem;">{approx_pill_html}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            col_orig, col_ai = st.columns([1.05, 0.95], gap="medium")
            with col_orig:
                original_html = highlight_approximate_phrases_html(
                    step.original_instruction or step.instruction,
                    approx_phrases,
                )
                approx_pill_html = "".join(
                    f'<span class="badge badge-approx">“{esc(p)}”</span>' for p in approx_phrases
                )
                st.markdown(
                    f"""
                    <div class="original-box">
                        <div class="panel-eyebrow audio">🎙️ Original Spoken Instruction (Evidence)</div>
                        <div style="font-size:0.97rem;line-height:1.52;color:#1B3824;">{original_html}</div>
                        <div style="margin-top:0.5rem;font-size:0.8rem;color:#355E42;">
                            <strong>Timing:</strong> {esc(step.duration_note)}
                        </div>
                        {f'<div style="margin-top:0.4rem;">{approx_pill_html}</div>' if approx_pill_html else ''}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with col_ai:
                ai_text = (step.beginner_explanation or "No beginner note available.").replace("[MOCK AI]", "").strip()
                st.markdown(
                    f"""
                    <div class="ai-box">
                        <div class="panel-eyebrow ai">✨ Mock AI Beginner Explanation (Not in Original Video)</div>
                        <div style="font-size:0.93rem;line-height:1.52;color:#422357;">{esc(ai_text)}</div>
                        <div style="margin-top:0.5rem;font-size:0.75rem;color:#6D4B83;">
                            Generated locally as a test suggestion — always trust the original speaker's cues first.
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        matched = _find_closest_frame(step, observations)
        if matched and Path(matched.image_path).exists():
            img_col, cue_col = st.columns([0.36, 0.64], gap="medium")
            with img_col:
                st.image(
                    matched.image_path,
                    caption=f"Keyframe @ {format_timestamp(matched.timestamp_seconds)}",
                    width="stretch",
                )
            with cue_col:
                cues_text = " · ".join(step.visual_indicators or matched.color_and_texture_cues)
                st.markdown(
                    f"""
                    <div class="video-cue-box">
                        <div class="panel-eyebrow video">🎞️ Matched OpenCV Keyframe Cue ({format_timestamp(matched.timestamp_seconds)})</div>
                        <div style="color:#1E3F5E;">{esc(cues_text)}</div>
                        <div style="margin-top:0.25rem;font-size:0.75rem;color:#4A6B8A;">
                            Local heuristic only (color tone / brightness) — no vision LLM executed.
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        elif step.visual_indicators:
            cues_text = " · ".join(step.visual_indicators)
            st.markdown(
                f"""
                <div class="video-cue-box">
                    <div class="panel-eyebrow video">🎞️ Visual Cue</div>
                    <div style="color:#1E3F5E;">{esc(cues_text)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_recipe_view_page() -> None:
    recipe: Optional[StructuredRecipe] = st.session_state.get("active_recipe")
    pipeline_result: Optional[LocalPipelineResult] = st.session_state.get("last_pipeline_result")

    # Only show frame/audio diagnostics if pipeline_result matches active recipe
    if pipeline_result and recipe and pipeline_result.recipe.recipe_id != recipe.recipe_id:
        pipeline_result = None

    if recipe is None:
        st.info("No active recipe yet. Analyze a cooking video or open a saved recipe from your Family Cookbook.")
        c1, c2 = st.columns(2)
        if c1.button("🎬 Go to Upload & Analyze", type="primary"):
            st.session_state["active_page"] = "Upload & Analyze"
            st.rerun()
        if c2.button("📖 Open My Cookbook"):
            st.session_state["active_page"] = "My Cookbook"
            st.rerun()
        return

    render_hero(
        eyebrow="Grounded Recipe Record · Local MVP",
        title=recipe.recipe_name,
        subtitle=recipe.family_story or "Preserved family recipe with transparent evidence separation.",
    )

    # Top metadata & actions
    meta_col, action_col = st.columns([1.85, 1.85], gap="medium")
    with meta_col:
        langs = ", ".join(recipe.detected_languages) if recipe.detected_languages else "Not detected"
        st.markdown(
            f"**Source video:** `{recipe.source_video_filename or 'N/A'}`  &nbsp;·&nbsp; "
            f"**Languages:** `{langs}`  &nbsp;·&nbsp; "
            f"**Prep / Cook time:** _{recipe.cooking_time}_"
        )
    with action_col:
        btn1, btn2, btn3 = st.columns(3)
        storage = CookbookStorageService()
        if btn1.button("💾 Save", width="stretch"):
            storage.save_recipe(recipe)
            st.toast(f"Saved '{recipe.recipe_name}' to My Cookbook!")
        recipe_json = json.dumps(recipe.model_dump(mode="json"), indent=2, ensure_ascii=False)
        btn2.download_button(
            label="⬇️ JSON",
            data=recipe_json,
            file_name=f"{recipe.recipe_id}.json",
            mime="application/json",
            width="stretch",
        )
        pdf_bytes = generate_recipe_pdf_bytes(recipe)
        btn3.download_button(
            label="📄 PDF",
            data=pdf_bytes,
            file_name=f"{recipe.recipe_id}.pdf",
            mime="application/pdf",
            width="stretch",
        )

    # Inline Edit & Save Recipe expander
    with st.expander("✏️ Edit & Save Recipe (Preserve Family Tweaks)", expanded=False):
        with st.form(key=f"edit_recipe_form_{recipe.recipe_id}"):
            edited_name = st.text_input("Recipe Title", value=recipe.recipe_name)
            edited_story = st.text_area("Family Story", value=recipe.family_story or "", height=80)
            ec1, ec2 = st.columns(2)
            edited_prep = ec1.text_input("Preparation Time", value=recipe.preparation_time)
            edited_cook = ec2.text_input("Cooking Time", value=recipe.cooking_time)
            edited_tips_raw = st.text_area(
                "Original Cook's Tips (one per line)",
                value="\n".join(recipe.grandmas_special_tips),
                height=85,
            )
            st.caption("Edit individual step instructions or beginner notes below:")
            edited_steps = []
            for step in recipe.steps:
                sc1, sc2 = st.columns(2)
                new_orig = sc1.text_area(
                    f"Step {step.step_number} — Original instruction",
                    value=step.original_instruction or step.instruction,
                    height=70,
                    key=f"edit_orig_{recipe.recipe_id}_{step.step_number}",
                )
                new_ai = sc2.text_area(
                    f"Step {step.step_number} — AI beginner note",
                    value=step.beginner_explanation or "",
                    height=70,
                    key=f"edit_ai_{recipe.recipe_id}_{step.step_number}",
                )
                edited_steps.append((step, new_orig, new_ai))

            submitted = st.form_submit_button("💾 Save Edits to My Cookbook", type="primary")
            if submitted:
                updated_steps = [
                    step.model_copy(
                        update={
                            "original_instruction": new_orig.strip() or step.original_instruction,
                            "instruction": new_orig.strip() or step.instruction,
                            "beginner_explanation": new_ai.strip() or None,
                            "contains_ai_inference": bool(new_ai.strip()),
                        }
                    )
                    for step, new_orig, new_ai in edited_steps
                ]
                updated_recipe = recipe.model_copy(
                    update={
                        "recipe_name": edited_name.strip() or recipe.recipe_name,
                        "family_story": edited_story.strip() or None,
                        "preparation_time": edited_prep.strip() or "Not specified in the original video.",
                        "cooking_time": edited_cook.strip() or "Not specified in the original video.",
                        "grandmas_special_tips": [t.strip() for t in edited_tips_raw.splitlines() if t.strip()],
                        "steps": updated_steps,
                    }
                )
                storage.save_recipe(updated_recipe)
                st.session_state["active_recipe"] = updated_recipe
                st.toast(f"Updated '{updated_recipe.recipe_name}'!")
                st.rerun()

    # Warnings strip (transparency about mock/cloud mode)
    if pipeline_result and not pipeline_result.is_mock_pipeline:
        engine_label = getattr(pipeline_result, "orchestration_engine", "aws")
        usage = getattr(pipeline_result, "bedrock_usage", None)
        out_uri = getattr(pipeline_result, "recipe_output_s3_uri", None)
        cost_text = f" · Est. Bedrock cost: ~${usage.estimated_cost_usd:.5f} ({usage.input_tokens + usage.output_tokens} tokens)" if usage else ""
        st.success(
            f"☁️ **AWS Cloud Recipe** · Engine: `{engine_label}`{cost_text}"
            + (f" · S3 output: `{out_uri}`" if out_uri else "")
        )
    if recipe.analysis_warnings:
        with st.expander("ℹ️ Pipeline Notes & Warnings", expanded=False):
            for w in recipe.analysis_warnings:
                st.markdown(f"- {w}")

    # Evidence metrics strip
    render_metric_strip(
        [
            {"label": "Original Audio", "value": len(recipe.transparency.from_audio), "sub": "Spoken segments", "variant": "audio"},
            {"label": "OpenCV Frames", "value": len(recipe.transparency.from_video), "sub": "Local visual cues", "variant": "video"},
            {"label": "Mock AI Notes", "value": len(recipe.transparency.ai_inferred), "sub": "Labeled suggestions", "variant": "ai"},
            {"label": "Unknown / Missing", "value": len(recipe.transparency.unknown), "sub": "Unstated qty/times", "variant": "unk"},
            {"label": "Ingredients", "value": len(recipe.ingredients), "sub": f"{sum(1 for i in recipe.ingredients if not i.quantity_specified)} approximate", "variant": ""},
        ]
    )

    view_mode = st.radio(
        "Transparency View Mode",
        options=["Side-by-Side (Original vs AI)", "Original Evidence Only"],
        horizontal=True,
        help="Switch to 'Original Evidence Only' to hide all AI-generated beginner suggestions and view only grounded instructions.",
    )

    observations = pipeline_result.frame_observations if pipeline_result else []

    tab_steps, tab_ing, tab_frames, tab_audio, tab_ledger, tab_tips = st.tabs(
        [
            f"🪜 Steps ({len(recipe.steps)})",
            f"🧂 Ingredients ({len(recipe.ingredients)})",
            f"🎞️ Frames & Timeline ({len(observations)})",
            "🎙️ Audio Transcript",
            "🔍 Transparency Ledger",
            "💡 Tips & Mistakes",
        ]
    )

    # ── TAB 1: Steps ─────────────────────────────────────────────────────────
    with tab_steps:
        if view_mode == "Original Evidence Only":
            st.success("Showing **original spoken instructions and OpenCV visual cues only**. All mock AI suggestions are hidden.")
        else:
            st.markdown(
                '<span class="badge badge-audio">Left: Original Spoken Evidence</span> '
                '<span class="badge badge-ai">Right: Mock AI Suggestion (Not in Video)</span> '
                '<span class="badge badge-approx">Highlighted: Approximate / Andaaz Phrase</span>',
                unsafe_allow_html=True,
            )
        for step in recipe.steps:
            _render_step_card(step, observations, view_mode)

    # ── TAB 2: Ingredients ───────────────────────────────────────────────────
    with tab_ing:
        st.markdown("#### Extracted Ingredients (Preserving *Andaaz Se* Phrasing)")
        st.caption(
            "Approximate expressions like *'thoda sa'*, *'chutki bhar'*, and *'swaad anusaar'* are preserved verbatim. "
            "Exact measurements are never fabricated when missing from the original instructions."
        )
        if not recipe.ingredients:
            st.warning("No recognizable ingredients were extracted. Try adding clearer ingredient names in the transcript panel.")
        else:
            rows: List[Dict[str, str]] = []
            for ing in recipe.ingredients:
                rows.append(
                    {
                        "Ingredient": ing.name,
                        "Original Spoken Expression": ing.original_expression or "—",
                        "Quantity / Status": ing.approximate_quantity or "Not specified",
                        "Exact Qty?": "✅ Yes" if ing.quantity_specified else "⚠️ Approximate / Missing",
                        "Source": ing.source.value.upper(),
                        "Notes": ing.notes,
                    }
                )
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

            # Quick badge summary
            specified = [i.name for i in recipe.ingredients if i.quantity_specified]
            approx = [i.name for i in recipe.ingredients if not i.quantity_specified]
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(
                    f"""
                    <div class="original-box">
                        <div class="panel-eyebrow audio">Explicit Quantities ({len(specified)})</div>
                        <div>{esc(', '.join(specified) if specified else 'None explicitly specified in the original video.')}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with c2:
                st.markdown(
                    f"""
                    <div class="andaaz-card-warm">
                        <div class="panel-eyebrow" style="color:#8A4D08;">Andaaz / Unspecified Quantities ({len(approx)})</div>
                        <div>{esc(', '.join(approx) if approx else 'All ingredients had explicit measures.')}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # ── TAB 3: Frames & Timeline ─────────────────────────────────────────────
    with tab_frames:
        st.markdown("#### Modular OpenCV Extracted Keyframes")
        if pipeline_result and pipeline_result.video_result:
            vr = pipeline_result.video_result
            meta = vr.metadata
            st.caption(
                f"Video: `{meta.filename}` · {meta.width}×{meta.height} · {meta.fps:.1f} FPS · "
                f"{meta.duration_seconds:.1f}s · Scanned {vr.sampled_frame_count} samples → Kept {len(vr.frames)} keyframes."
            )

            # Timeline chart of brightness & scene change score
            chart_df = pd.DataFrame(
                [
                    {
                        "Timestamp (s)": f.timestamp_seconds,
                        "Change Score": f.change_score,
                        "Warmth Ratio": f.warmth_ratio,
                        "Tone": f.dominant_tone,
                    }
                    for f in vr.frames
                ]
            ).set_index("Timestamp (s)")
            st.line_chart(chart_df[["Change Score", "Warmth Ratio"]], height=200)

            cols = st.columns(3, gap="medium")
            for idx, frame in enumerate(vr.frames):
                with cols[idx % 3]:
                    if Path(frame.image_path).exists():
                        st.image(frame.image_path, width="stretch")
                    st.markdown(
                        f"""
                        <div class="video-cue-box" style="margin-top:0.2rem;margin-bottom:0.8rem;">
                            {timestamp_badge_html(frame.timestamp_seconds)}
                            <span class="badge badge-video">{esc(frame.selection_reason.replace('_', ' '))}</span>
                            <div style="margin-top:0.3rem;font-weight:600;color:#1E3F5E;">{esc(frame.dominant_tone)}</div>
                            <div style="font-size:0.78rem;color:#4A6B8A;">
                                Change: {frame.change_score:.2f} · Brightness: {frame.mean_brightness:.0f}/255 · Warmth: {frame.warmth_ratio:.0%}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
        elif recipe.visual_cooking_indicators:
            st.info("Saved recipe summary — OpenCV frame thumbnails are shown during the active analysis session.")
            for ind in recipe.visual_cooking_indicators:
                st.markdown(f"- {ind}")
        else:
            st.info("No OpenCV frames were extracted for this run (preset-only mode or visual analysis disabled).")

    # ── TAB 4: Audio Transcript ──────────────────────────────────────────────
    with tab_audio:
        st.markdown("#### Local Audio-Processing Interface & Transcript")
        if pipeline_result:
            ao = pipeline_result.audio_output
            st.markdown(f"**Transcript Source:** `{ao.transcript_source_label}`")
            probe = ao.probe_info
            p_cols = st.columns(3)
            p_cols[0].metric("ffmpeg", "Installed" if probe.ffmpeg_available else "Not found")
            p_cols[1].metric("ffprobe", "Installed" if probe.ffprobe_available else "Not found")
            p_cols[2].metric(
                "Audio Stream",
                "Detected" if probe.has_audio_stream else ("None" if probe.has_audio_stream is False else "Not probed"),
            )
            for note in probe.notes:
                st.caption(f"• {note}")

            st.markdown("##### Timestamped Segments")
            for seg in ao.transcript.segments:
                highlighted = highlight_approximate_phrases_html(seg.text, seg.approximate_phrases)
                st.markdown(
                    f"""
                    <div class="ledger-item ledger-audio">
                        {timestamp_badge_html(seg.start_time)} → {timestamp_badge_html(seg.end_time)}
                        <span class="badge badge-audio">{esc(seg.language_code or 'unknown')}</span>
                        <div style="margin-top:0.25rem;color:#1D3B27;">{highlighted}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("Detailed audio probe metadata is attached during the live analysis session.")
            for step in recipe.steps:
                if step.original_instruction:
                    st.markdown(f"- **Step {step.step_number}:** {step.original_instruction}")

    # ── TAB 5: Transparency Ledger ───────────────────────────────────────────
    with tab_ledger:
        st.markdown("#### 4-Way Transparency Ledger")
        st.caption(
            "Every claim in Andaaz Se is explicitly categorized by its origin so families always know what came "
            "from the original cook versus what was inferred or left unspecified."
        )
        l_col1, l_col2 = st.columns(2, gap="medium")
        with l_col1:
            st.markdown("##### 🎙️ From Audio (Original Speech)")
            render_ledger_list(recipe.transparency.from_audio, "audio", "No audio provenance entries.")
            st.markdown("##### 🎞️ From Video (OpenCV Keyframes)")
            render_ledger_list(recipe.transparency.from_video, "video", "No visual frame entries.")
        with l_col2:
            st.markdown("##### ✨ AI-Inferred (Mock Suggestions)")
            render_ledger_list(recipe.transparency.ai_inferred, "ai", "No AI-inferred entries.")
            st.markdown("##### ❓ Unknown / Not Specified")
            render_ledger_list(recipe.transparency.unknown, "unk", "No unspecified details flagged.")

    # ── TAB 6: Tips & Mistakes ───────────────────────────────────────────────
    with tab_tips:
        t_col1, t_col2 = st.columns(2, gap="medium")
        with t_col1:
            tips_li = "".join(f"<li style='margin-bottom:0.4rem;'>{esc(tip)}</li>" for tip in recipe.grandmas_special_tips)
            tips_body = (
                f"<ul style='margin:0.4rem 0 0 1.1rem;padding:0;color:#1D3B27;line-height:1.5;'>{tips_li}</ul>"
                if tips_li
                else "<div style='color:#4A6B52;font-size:0.88rem;'>No explicit tips extracted from the original speech.</div>"
            )
            st.markdown(
                f"""
                <div class="original-box">
                    <div class="panel-eyebrow audio">👵 Original Cook's Tips (From Video/Audio)</div>
                    {tips_body}
                </div>
                """,
                unsafe_allow_html=True,
            )

        with t_col2:
            if view_mode == "Original Evidence Only":
                st.info("AI-inferred beginner explanations and common mistakes are hidden in **Original Evidence Only** mode.")
            else:
                exp_li = "".join(
                    f"<li style='margin-bottom:0.35rem;'>{esc(e.replace('[MOCK AI]', '').strip())}</li>"
                    for e in recipe.beginner_explanations
                ) or "<li>No beginner explanations available.</li>"
                mist_li = "".join(
                    f"<li style='margin-bottom:0.35rem;'>{esc(m.replace('[MOCK AI]', '').strip())}</li>"
                    for m in recipe.common_mistakes
                ) or "<li>No common mistakes flagged.</li>"
                st.markdown(
                    f"""
                    <div class="ai-box">
                        <div class="panel-eyebrow ai">✨ Mock AI Beginner Explanations &amp; Common Mistakes</div>
                        <div style="font-weight:700;font-size:0.85rem;color:#422357;margin-top:0.35rem;">Beginner Explanations</div>
                        <ul style="margin:0.25rem 0 0.7rem 1.1rem;padding:0;color:#422357;font-size:0.9rem;line-height:1.48;">{exp_li}</ul>
                        <div style="font-weight:700;font-size:0.85rem;color:#422357;">Common Mistakes to Watch Out For</div>
                        <ul style="margin:0.25rem 0 0 1.1rem;padding:0;color:#422357;font-size:0.9rem;line-height:1.48;">{mist_li}</ul>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
