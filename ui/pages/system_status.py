"""Local MVP System Status & Diagnostics page (secret-free)."""

from __future__ import annotations

import platform

import cv2
import pandas as pd
import PIL
import streamlit as st

from config.settings import get_settings
from processing.audio_processor import LocalMockAudioProcessor
from services.aws_session import inspect_local_aws_config, verify_sts_identity
from services.bedrock_service import BedrockService
from services.cache_service import LocalCacheService
from services.s3_service import S3Service
from services.storage_service import CookbookStorageService
from ui.components import render_hero, render_local_mode_banner, render_metric_strip


def render_system_status_page() -> None:
    settings = get_settings()
    settings.ensure_local_dirs()
    audio_tools = LocalMockAudioProcessor().check_tools()
    cookbook = CookbookStorageService()
    aws_report = inspect_local_aws_config(settings)
    is_aws_mode = st.session_state.get("execution_mode", "mock") == "aws"

    render_hero(
        eyebrow="Diagnostics · Secret-Free Summary",
        title="Local Environment & AWS Readiness",
        subtitle=(
            "Inspect local media tools, modular AWS backends, and safe offline configuration checks. "
            "No live AWS API calls are made unless you click the explicit verification button below."
        ),
    )
    if not is_aws_mode:
        render_local_mode_banner()

    render_metric_strip(
        [
            {"label": "Python", "value": platform.python_version(), "sub": "Local runtime", "variant": "audio"},
            {"label": "OpenCV", "value": cv2.__version__, "sub": "Keyframe extraction", "variant": "video"},
            {"label": "Streamlit", "value": st.__version__, "sub": "Frontend UI", "variant": ""},
            {"label": "Cookbook", "value": cookbook.count(), "sub": "Saved local recipes", "variant": "ai"},
            {
                "label": "AWS Config",
                "value": "READY" if (aws_report.config_ready and aws_report.credentials_found) else "MOCK",
                "sub": aws_report.region,
                "variant": "audio" if (aws_report.config_ready and aws_report.credentials_found) else "unk",
            },
        ]
    )

    st.markdown("### Modular Pipeline Readiness")
    arch_rows = [
        {"Module": "Streamlit Frontend", "Current Implementation": "ui/ + app.py (Mock / AWS toggle)", "Status": "🟢 Active"},
        {"Module": "Frame Extraction", "Current Implementation": "processing/video_processor.py (OpenCV)", "Status": "🟢 Active"},
        {"Module": "Local Audio Interface", "Current Implementation": "processing/audio_processor.py (LocalMockAudioProcessor)", "Status": "🟢 Active (Default)"},
        {"Module": "Amazon S3 Handler", "Current Implementation": "services/s3_service.py (AES256 + cleanup)", "Status": "🟢 Implemented" if not aws_report.missing_for_s3 else "🟡 Awaiting .env"},
        {"Module": "Amazon Transcribe", "Current Implementation": "services/transcribe_service.py (hi-IN + en-IN)", "Status": "🟢 Implemented" if not aws_report.missing_for_transcribe else "🟡 Awaiting .env"},
        {"Module": "Amazon Bedrock", "Current Implementation": "services/bedrock_service.py (Converse + Vision + cache)", "Status": "🟢 Implemented" if not aws_report.missing_for_bedrock else "🟡 Awaiting .env"},
        {"Module": "Strands Agents", "Current Implementation": "agents/andaaz_agent.py + prompts.py + tools.py", "Status": "🟢 Implemented" if not aws_report.missing_for_bedrock else "🟡 Awaiting .env"},
        {"Module": "Recipe Storage", "Current Implementation": "services/storage_service.py (data/cookbook.json)", "Status": "🟢 Active"},
    ]
    st.dataframe(pd.DataFrame(arch_rows), width="stretch", hide_index=True)

    st.markdown("### $25 AWS Credit Safety Guardrails & Cache")
    cache = LocalCacheService()
    cstats = cache.stats()
    gc1, gc2 = st.columns([1.4, 1.0], gap="medium")
    with gc1:
        guard_rows = [
            {"Guardrail": "Strict Spending Limit", "Setting": "$25.00 promotional credit budget (manual AWS Budget alerts recommended)"},
            {"Guardrail": "Preferred Model", "Setting": "apac.amazon.nova-lite-v1:0 (low-cost multimodal; ~$0.001–$0.003 / video)"},
            {"Guardrail": "Video Duration Cap", "Setting": "Default 300s (5 min) configurable slider on Upload & Analyze"},
            {"Guardrail": "Frame Extraction Cap", "Setting": f"{settings.max_extracted_frames} keyframes max, resized to {settings.frame_max_width}px"},
            {"Guardrail": "Persistent Disk Cache", "Setting": f"{cstats['entries']} cached response(s) ({cstats['size_kb']} KB) in data/cache/"},
            {"Guardrail": "Always-On Servers", "Setting": "None (zero EC2, RDS, NAT Gateway, or OpenSearch Serverless)"},
        ]
        st.dataframe(pd.DataFrame(guard_rows), width="stretch", hide_index=True)
    with gc2:
        st.info(
            "Cached Bedrock vision and recipe JSON outputs prevent duplicate charges across demo reruns."
        )
        if st.button("🧹 Clear Local Cache", width="stretch"):
            removed = cache.clear()
            st.toast(f"Cleared {removed} cached response file(s).")
            st.rerun()

    st.markdown("### On-Demand Read-Only AWS Connection Check (Free)")
    st.caption(
        "Clicking the button below runs only free, read-only calls (`sts:GetCallerIdentity`, `s3:HeadBucket`, "
        "`bedrock:ListInferenceProfiles`). Nothing is uploaded or created."
    )
    if st.button("🔎 Verify AWS Connectivity (Read-Only)", type="secondary"):
        with st.spinner("Running read-only AWS checks..."):
            sts_res = verify_sts_identity(settings)
            st.json({"sts": sts_res.model_dump()})
            if sts_res.authenticated and not settings.missing_s3_config():
                st.json({"s3": S3Service(settings).check_bucket_access()})
            if sts_res.authenticated and settings.aws_region:
                st.json({"bedrock": BedrockService(settings).check_model_availability()})

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.markdown("### Local Tool & Directory Checks")
        checks = [
            {"Item": "Pillow (PIL)", "Value": PIL.__version__},
            {"Item": "ffmpeg on PATH", "Value": audio_tools["ffmpeg"] or "Not installed (optional)"},
            {"Item": "ffprobe on PATH", "Value": audio_tools["ffprobe"] or "Not installed (optional)"},
            {"Item": "Frames Directory", "Value": str(settings.frames_dir)},
            {"Item": "Cookbook JSON", "Value": str(settings.cookbook_file_path)},
            {"Item": "Max Video Limit", "Value": f"{settings.max_video_mb} MB"},
            {"Item": "Max Extracted Frames", "Value": str(settings.max_extracted_frames)},
        ]
        st.dataframe(pd.DataFrame(checks), width="stretch", hide_index=True)

    with c2:
        st.markdown("### Existing Config Summary (Read-Only, Secret-Free)")
        summary = settings.config_summary()
        st.json(
            {
                "mode": "LOCAL_MVP_NO_AWS",
                "aws_region_configured": summary["aws_region_configured"],
                "s3_bucket_configured": summary["s3_bucket_configured"],
                "bedrock_model_configured": summary["bedrock_model_configured"],
                "transcribe_language_mode": summary["transcribe_language_mode"],
                "transcribe_language_options": summary["transcribe_language_options"],
                "visual_analysis_enabled": summary["visual_analysis_enabled"],
                "max_extracted_frames": summary["max_extracted_frames"],
                "max_video_mb": summary["max_video_mb"],
            }
        )
        st.caption("No existing configuration files or Pydantic schemas were overwritten.")
