"""Andaaz Se — Winter Hacks 2026 Streamlit Application.

Runs in Local Mock Mode by default (zero AWS credentials required).
Toggle to AWS Cloud Mode in the sidebar once your `ap-south-1` AWS account,
S3 bucket, Bedrock Nova Lite model access, and CLI profile are configured.

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from config.settings import get_settings
from services.aws_session import inspect_local_aws_config
from services.storage_service import CookbookStorageService
from ui.pages import (
    render_analyze_page,
    render_cookbook_page,
    render_home_page,
    render_recipe_view_page,
    render_system_status_page,
)
from ui.theme import inject_theme

NAV_OPTIONS = [
    "Home",
    "Upload & Analyze",
    "Recipe View",
    "My Cookbook",
    "System Status",
]


def _init_session_state() -> None:
    st.session_state.setdefault("active_page", "Home")
    st.session_state.setdefault("sidebar_nav", st.session_state["active_page"])
    st.session_state.setdefault("execution_mode", "mock")
    st.session_state.setdefault("active_recipe", None)
    st.session_state.setdefault("last_pipeline_result", None)
    st.session_state.setdefault("last_run_error", None)


def _render_sidebar() -> str:
    cookbook_count = CookbookStorageService().count()
    active_recipe = st.session_state.get("active_recipe")

    with st.sidebar:
        st.markdown(
            """
            <div style="padding:0.25rem 0 0.65rem 0;border-bottom:1px solid #DFD3BF;margin-bottom:0.8rem;">
                <div style="font-family:'Fraunces',Georgia,serif;font-size:1.7rem;font-weight:700;color:#2B2118;line-height:1.1;">
                    🍲 Andaaz Se
                </div>
                <div style="font-size:0.8rem;color:#7A6652;margin-top:0.25rem;font-style:italic;">
                    Every family recipe has a story.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        aws_report = inspect_local_aws_config()
        exec_mode = st.radio(
            "Execution Mode",
            options=["mock", "aws"],
            format_func=lambda m: "🧪 Local Mock Mode (Default)" if m == "mock" else "☁️ AWS Cloud Mode",
            key="execution_mode",
            help="Local Mock Mode requires zero AWS credentials. Switch to AWS Cloud Mode once your account & .env are ready.",
        )

        if exec_mode == "mock":
            st.markdown(
                """
                <div style="background:#FFF7E6;border:1px solid #E9C67B;border-radius:10px;padding:0.5rem 0.7rem;font-size:0.78rem;color:#6B460B;margin-bottom:0.85rem;">
                    <strong>● LOCAL MOCK MODE</strong><br/>
                    Zero AWS calls. Safe offline testing active.
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif aws_report.config_ready and aws_report.credentials_found:
            st.markdown(
                f"""
                <div style="background:#EBF5EE;border:1px solid #9EC9AB;border-radius:10px;padding:0.5rem 0.7rem;font-size:0.78rem;color:#1F5B35;margin-bottom:0.85rem;">
                    <strong>● AWS CLOUD MODE READY</strong><br/>
                    Region: <code>{aws_report.region}</code>. Calls run only when approved.
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div style="background:#FDECEC;border:1px solid #E4A6A6;border-radius:10px;padding:0.5rem 0.7rem;font-size:0.78rem;color:#7A2424;margin-bottom:0.85rem;">
                    <strong>● AWS NOT CONFIGURED YET</strong><br/>
                    Check <em>System Status</em> or <code>AWS_SETUP.md</code>, or use Local Mock Mode.
                </div>
                """,
                unsafe_allow_html=True,
            )

        current_page = st.session_state.get("active_page", "Home")
        if current_page not in NAV_OPTIONS:
            current_page = "Home"
        st.session_state["sidebar_nav"] = current_page

        def _on_nav_change() -> None:
            st.session_state["active_page"] = st.session_state["sidebar_nav"]

        selected = st.radio(
            "Navigation",
            options=NAV_OPTIONS,
            format_func=lambda name: {
                "Home": "🏠  Home / Dashboard",
                "Upload & Analyze": "🎬  Upload & Analyze",
                "Recipe View": "🧾  Recipe View",
                "My Cookbook": f"📖  My Cookbook ({cookbook_count})",
                "System Status": "🛠️  System Status",
            }.get(name, name),
            key="sidebar_nav",
            on_change=_on_nav_change,
            label_visibility="collapsed",
        )
        active = st.session_state.get("active_page", selected)

        if active_recipe is not None:
            st.markdown("---")
            st.caption("Active Recipe")
            st.markdown(f"**{active_recipe.recipe_name}**")
            st.caption(f"{len(active_recipe.steps)} steps · {len(active_recipe.ingredients)} ingredients")

        st.markdown("---")
        st.markdown(
            """
            <div style="font-size:0.74rem;color:#7A6652;line-height:1.45;">
                <strong>Transparency Color Key</strong><br/>
                <span class="badge badge-audio">Audio</span> Original speech<br/>
                <span class="badge badge-video">Video</span> Visual frame cue<br/>
                <span class="badge badge-ai">AI Note</span> Suggested help<br/>
                <span class="badge badge-unk">Unknown</span> Missing detail
            </div>
            """,
            unsafe_allow_html=True,
        )
    return active


def main() -> None:
    st.set_page_config(
        page_title="Andaaz Se · Family Recipe Intelligence",
        page_icon="🍲",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    get_settings().ensure_local_dirs()
    _init_session_state()
    inject_theme()

    active_page = _render_sidebar()

    if active_page == "Home":
        render_home_page()
    elif active_page == "Upload & Analyze":
        render_analyze_page()
    elif active_page == "Recipe View":
        render_recipe_view_page()
    elif active_page == "My Cookbook":
        render_cookbook_page()
    elif active_page == "System Status":
        render_system_status_page()


if __name__ == "__main__":
    main()
