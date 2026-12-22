"""Upload & Analyze page for Andaaz Se local MVP."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import streamlit as st

from config.settings import get_settings
from processing.audio_processor import DEMO_TRANSCRIPTS, LocalMockAudioProcessor
from processing.video_processor import (
    FrameExtractionConfig,
    VideoValidationError,
    generate_demo_cooking_video,
)
from services.aws_pipeline import AWSPipelineOrchestrator
from services.aws_session import AWSConfigurationError, inspect_local_aws_config
from services.mock_recipe_pipeline import LocalPipelineOrchestrator
from ui.components import render_hero, render_local_mode_banner
from utils.helpers import generate_job_id, is_supported_video


PRESET_LABELS = {
    "tadka_dal": "Dadi's Tadka Dal (Hinglish)",
    "aloo_gobi": "Nani's Sukhi Aloo Gobi (Hinglish)",
    "masala_chai": "Amma's Kadak Masala Chai (Hinglish)",
}

SAMPLE_USER_TRANSCRIPT = """[00:02] Aaj hum simple jeera aloo banayenge, bilkul ghar ke style mein.
[00:09] Kadhai mein 2 tbsp ghee garam karo.
[00:16] Jab halka garam ho jaye toh jeera aur chutki bhar hing daal do.
[00:25] Ab kati hui aalu daal kar dhimi aanch par jab tak colour change na ho, pakao.
[00:38] Swaad anusaar namak, chutki bhar haldi aur thoda sa laal mirch powder andaaz se mila do.
[00:50] Aakhir mein mutthi bhar hara dhaniya daal kar 2 minutes aur bhun lo, garma garam serve karo."""


def render_analyze_page() -> None:
    settings = get_settings()
    settings.ensure_local_dirs()
    is_aws_mode = st.session_state.get("execution_mode", "mock") == "aws"
    aws_report = inspect_local_aws_config(settings) if is_aws_mode else None

    render_hero(
        eyebrow="AWS Cloud Mode · ap-south-1" if is_aws_mode else "Local MVP Pipeline · Default Safe Mode",
        title="Turn a Family Cooking Video into a Grounded Recipe",
        subtitle=(
            "Upload an MP4 or MOV clip to extract visual keyframes with OpenCV, transcribe Hindi/English "
            "audio with Amazon Transcribe, and synthesize a grounded recipe with Amazon Bedrock + Strands Agents."
            if is_aws_mode
            else "Upload an MP4 or MOV clip to extract visual keyframes with OpenCV, inspect audio via the "
            "local interface, and generate a structured recipe that strictly separates original spoken "
            "instructions from mock AI suggestions."
        ),
    )

    if is_aws_mode and aws_report is not None:
        if aws_report.config_ready and aws_report.credentials_found:
            st.success(
                f"☁️ **AWS Cloud Mode** active (region `{aws_report.region}`). "
                "Live API calls only run when you explicitly confirm below."
            )
        else:
            missing = sorted(set(aws_report.missing_for_s3 + aws_report.missing_for_transcribe + aws_report.missing_for_bedrock))
            st.warning(
                "☁️ **AWS Cloud Mode is not fully configured yet.** "
                + (f"Missing in `.env`: `{', '.join(missing)}`. " if missing else "")
                + ("" if aws_report.credentials_found else "No local AWS credentials detected. ")
                + "Switch to **Local Mock Mode** in the sidebar to test safely, or follow `AWS_SETUP.md`."
            )
    else:
        render_local_mode_banner()

    left_col, right_col = st.columns([1.15, 1.0], gap="large")

    # ── LEFT: Video Upload / Sample Video ────────────────────────────────────
    with left_col:
        st.markdown("### 1. Cooking Video Input")
        input_mode = st.radio(
            "Choose video source",
            options=["Upload cooking video (MP4/MOV)", "Use generated local demo video", "Preset recipe only (no video)"],
            horizontal=False,
            key="video_input_mode",
        )

        uploaded_file = None
        demo_video_path: Optional[Path] = None

        if input_mode == "Upload cooking video (MP4/MOV)":
            uploaded_file = st.file_uploader(
                f"Upload cooking video (max {settings.max_video_mb} MB)",
                type=["mp4", "mov"],
                accept_multiple_files=False,
                help="Supported formats: MP4 and MOV. Files stay strictly local under data/uploads/.",
            )
            if uploaded_file is not None:
                size_mb = uploaded_file.size / (1024 * 1024)
                if not is_supported_video(uploaded_file.name):
                    st.error("Unsupported file format. Please upload an MP4 or MOV video.")
                elif size_mb > settings.max_video_mb:
                    st.error(f"File is {size_mb:.1f} MB, which exceeds the {settings.max_video_mb} MB local limit.")
                else:
                    st.success(f"Ready: **{uploaded_file.name}** ({size_mb:.2f} MB)")
                    st.video(uploaded_file)

        elif input_mode == "Use generated local demo video":
            st.info(
                "Generates a lightweight 12-second synthetic storyboard MP4 using OpenCV so you can test "
                "scene-change detection, tone analysis, and timestamped frames immediately."
            )
            demo_path = settings.local_data_dir / "demo_cooking_clip.mp4"
            if demo_path.exists():
                demo_video_path = demo_path
                st.caption(f"Demo clip ready locally: `{demo_path.name}` ({demo_path.stat().st_size / 1024:.0f} KB)")
            if st.button("🔄 Regenerate Demo Cooking Clip", width="content"):
                with st.spinner("Generating synthetic cooking video with OpenCV..."):
                    generate_demo_cooking_video(demo_path, duration_seconds=12.0, fps=10.0)
                    demo_video_path = demo_path
                st.success("Synthetic demo cooking video generated!")
                st.rerun()

            if demo_video_path is None:
                with st.spinner("Preparing demo video for first run..."):
                    generate_demo_cooking_video(demo_path, duration_seconds=12.0, fps=10.0)
                    demo_video_path = demo_path
                st.caption(f"Created `{demo_path.name}` ({demo_path.stat().st_size / 1024:.0f} KB)")

            st.caption(
                "Note: OpenCV writes `mp4v` locally, which some browsers do not preview inline; "
                "frame extraction will still display all extracted JPEG keyframes cleanly."
            )
        else:
            st.info(
                "Runs the audio transcript & mock recipe transparency pipeline directly without decoding a video file."
            )

        # Modular OpenCV Settings
        with st.expander("🎞️ Modular OpenCV Frame Extraction Settings", expanded=False):
            enable_visual = st.toggle(
                "Enable OpenCV visual frame extraction",
                value=settings.enable_visual_analysis,
                help="Toggle independently without breaking transcript/recipe generation.",
            )
            ocv_col1, ocv_col2 = st.columns(2)
            with ocv_col1:
                max_frames = st.slider("Max extracted keyframes", min_value=2, max_value=20, value=min(10, settings.max_extracted_frames))
                frame_max_width = st.select_slider(
                    "Max frame width (px)",
                    options=[384, 512, 640, 768, 960],
                    value=settings.frame_max_width if settings.frame_max_width in [384, 512, 640, 768, 960] else 768,
                )
            with ocv_col2:
                change_threshold = st.slider(
                    "Scene-change threshold",
                    min_value=0.08,
                    max_value=0.75,
                    value=float(settings.frame_change_threshold),
                    step=0.02,
                    help="Lower values keep more subtle visual shifts; higher values keep only major transitions.",
                )
                jpeg_quality = st.slider("JPEG quality", min_value=50, max_value=95, value=int(settings.frame_jpeg_quality))
            max_duration_sec = st.slider(
                "Max video duration safety cap (seconds)",
                min_value=30,
                max_value=600,
                value=300,
                step=30,
                help="Cost guardrail protecting your $25 AWS credit budget against oversized uploads.",
            )

    # ── RIGHT: Audio & Transcript Mode ───────────────────────────────────────
    with right_col:
        st.markdown("### 2. Local Audio & Transcript Source")
        audio_tools = LocalMockAudioProcessor().check_tools()
        if audio_tools["ffmpeg"] and audio_tools["ffprobe"]:
            st.caption("🟢 Local `ffmpeg` & `ffprobe` detected — audio stream probing and WAV extraction available.")
        else:
            st.caption(
                "🟡 Local `ffmpeg`/`ffprobe` not installed on PATH — audio inspection is gracefully skipped. "
                "Mock/pasted transcript processing works fully without them."
            )

        transcript_mode = st.radio(
            "Spoken instruction source",
            options=["Mock family-recipe transcript (auto)", "Paste / edit own spoken transcript"],
            key="transcript_mode",
        )

        selected_preset = "tadka_dal"
        custom_transcript: Optional[str] = None

        if transcript_mode == "Mock family-recipe transcript (auto)":
            selected_preset = st.selectbox(
                "Select mock Hinglish cooking transcript",
                options=list(DEMO_TRANSCRIPTS.keys()),
                format_func=lambda k: PRESET_LABELS.get(k, k),
            )
            with st.expander("Preview mock spoken transcript lines"):
                for idx, line in enumerate(DEMO_TRANSCRIPTS[selected_preset]["lines"], start=1):  # type: ignore[index]
                    st.markdown(f"**{idx}.** {line}")
        else:
            if st.button("Load sample Hinglish transcript", type="secondary"):
                st.session_state["custom_transcript_text"] = SAMPLE_USER_TRANSCRIPT
            custom_transcript = st.text_area(
                "Paste spoken Hindi / Hinglish / English lines (optional `[MM:SS]` prefixes)",
                key="custom_transcript_text",
                height=190,
                placeholder="[00:05] Kadhai mein thoda sa ghee garam karo.\n[00:15] Jeera aur chutki bhar hing daal kar bhuno...",
            )

        language_choice = st.selectbox(
            "Language mode hint",
            options=[
                "Hinglish (hi-IN + en-IN)",
                "Hindi (hi-IN)",
                "English (en-IN)",
            ],
            index=0,
        )
        lang_map = {
            "Hinglish (hi-IN + en-IN)": ["hi-IN", "en-IN"],
            "Hindi (hi-IN)": ["hi-IN"],
            "English (en-IN)": ["en-IN"],
        }
        language_options = lang_map[language_choice]

        extract_wav = st.checkbox(
            "Attempt 16kHz mono WAV extraction (requires local ffmpeg)",
            value=False,
            disabled=not bool(audio_tools["ffmpeg"]),
        )
        auto_save = st.checkbox("Auto-save result to local Family Cookbook (data/cookbook.json)", value=True)

        # AWS Cloud Mode options (only shown when toggled ON)
        enable_bedrock_vision = True
        use_strands_agent = True
        upload_outputs_to_s3 = True
        delete_temp_video_after = False
        delete_transcribe_job_after = False
        aws_cost_confirmed = False

        if is_aws_mode:
            with st.expander("☁️ AWS Cloud Mode & Cost-Control Options", expanded=True):
                enable_bedrock_vision = st.checkbox(
                    "Run Amazon Bedrock Vision on extracted OpenCV keyframes",
                    value=True,
                    help="Uncheck to use local OpenCV heuristics instead and minimize Bedrock token usage.",
                )
                use_strands_agent = st.checkbox(
                    "Orchestrate with Strands Agents SDK (recommended)",
                    value=True,
                    help="Uncheck to call Amazon Bedrock Converse directly with fewer round-trips.",
                )
                upload_outputs_to_s3 = st.checkbox(
                    "Store structured recipe JSON output in S3",
                    value=True,
                )
                delete_temp_video_after = st.checkbox(
                    "Delete temporary uploaded video from S3 after processing",
                    value=True,
                    help="Keeps S3 storage cost near zero while retaining the compact JSON output.",
                )
                delete_transcribe_job_after = st.checkbox(
                    "Delete Transcribe job metadata after reading transcript",
                    value=False,
                )
                aws_cost_confirmed = st.checkbox(
                    "I approve running live AWS API calls (S3 / Transcribe / Bedrock) on my configured account",
                    value=False,
                )

    st.markdown("---")
    cta_col1, cta_col2 = st.columns([1.2, 2.0])
    with cta_col1:
        run_label = "☁️ Analyze with AWS Cloud" if is_aws_mode else "✨ Analyze & Build Recipe"
        run_clicked = st.button(run_label, type="primary", width="stretch")
    with cta_col2:
        if is_aws_mode:
            st.caption(
                "AWS pipeline: Local OpenCV keyframes → private S3 upload → Amazon Transcribe (hi-IN/en-IN) → "
                "Bedrock Vision + Strands Agents recipe synthesis."
            )
        else:
            st.caption(
                "All analysis runs locally in seconds: OpenCV keyframe extraction → local audio interface → "
                "transparent mock recipe synthesis (no external APIs or AWS credentials)."
            )

    if st.session_state.get("last_run_error"):
        err_col, retry_col = st.columns([2.2, 0.8])
        err_col.error(f"Last run failed: {st.session_state['last_run_error']}")
        if retry_col.button("🔁 Retry Run", width="stretch"):
            st.session_state["last_run_error"] = None
            run_clicked = True

    if run_clicked:
        if input_mode == "Upload cooking video (MP4/MOV)" and uploaded_file is None:
            st.warning("Please upload an MP4/MOV video, or switch to the generated demo video / preset mode.")
            return
        if transcript_mode == "Paste / edit own spoken transcript" and not (custom_transcript or "").strip():
            st.warning("Please paste at least one spoken instruction line, or switch to a mock family-recipe transcript.")
            return
        if is_aws_mode and not aws_cost_confirmed:
            st.warning("Please check the AWS approval box above before triggering live AWS API calls.")
            return

        frame_cfg = FrameExtractionConfig(
            max_extracted_frames=max_frames,
            frame_max_width=frame_max_width,
            frame_jpeg_quality=jpeg_quality,
            frame_change_threshold=change_threshold,
            max_video_mb=settings.max_video_mb,
            max_video_duration_seconds=float(max_duration_sec),
            output_base_dir=settings.frames_dir,
        )

        progress_bar = st.progress(0.0, text="Starting Andaaz Se pipeline...")
        status_note = st.empty()

        def _on_progress(fraction: float, message: str) -> None:
            clamped = max(0.0, min(1.0, fraction))
            progress_bar.progress(clamped, text=message)
            status_note.caption(f"Stage: {message}")

        try:
            target_video_path: Optional[Path] = None
            display_name: Optional[str] = None

            if is_aws_mode:
                if input_mode == "Preset recipe only (no video)":
                    progress_bar.empty()
                    status_note.empty()
                    st.warning("AWS Cloud Mode requires an uploaded cooking video (or the generated demo clip).")
                    return

                aws_orch = AWSPipelineOrchestrator()
                if input_mode == "Upload cooking video (MP4/MOV)" and uploaded_file is not None:
                    save_job_id = generate_job_id("upload")
                    target_video_path = aws_orch.save_uploaded_video(
                        filename=uploaded_file.name,
                        file_bytes=uploaded_file.getvalue(),
                        job_id=save_job_id,
                    )
                    display_name = uploaded_file.name
                elif input_mode == "Use generated local demo video" and demo_video_path is not None:
                    target_video_path = demo_video_path
                    display_name = demo_video_path.name

                result = aws_orch.run(
                    video_path=target_video_path,  # type: ignore[arg-type]
                    video_filename=display_name,
                    enable_visual_analysis=enable_visual,
                    enable_bedrock_vision=enable_bedrock_vision,
                    use_strands_agent=use_strands_agent,
                    frame_config=frame_cfg,
                    custom_transcript=custom_transcript if transcript_mode.startswith("Paste") else None,
                    language_options=language_options,
                    auto_save_local=auto_save,
                    upload_outputs_to_s3=upload_outputs_to_s3,
                    delete_temp_video_after=delete_temp_video_after,
                    delete_transcribe_job_after=delete_transcribe_job_after,
                    progress_callback=_on_progress,
                )
            else:
                orchestrator = LocalPipelineOrchestrator()
                if input_mode == "Upload cooking video (MP4/MOV)" and uploaded_file is not None:
                    save_job_id = generate_job_id("upload")
                    target_video_path = orchestrator.save_uploaded_video(
                        filename=uploaded_file.name,
                        file_bytes=uploaded_file.getvalue(),
                        job_id=save_job_id,
                    )
                    display_name = uploaded_file.name
                elif input_mode == "Use generated local demo video" and demo_video_path is not None:
                    target_video_path = demo_video_path
                    display_name = demo_video_path.name

                result = orchestrator.run(
                    video_path=target_video_path,
                    video_filename=display_name,
                    enable_visual_analysis=enable_visual,
                    frame_config=frame_cfg,
                    custom_transcript=custom_transcript if transcript_mode.startswith("Paste") else None,
                    preset_key=selected_preset,
                    language_options=language_options,
                    extract_wav=extract_wav,
                    auto_save=auto_save,
                    progress_callback=_on_progress,
                )

            st.session_state["last_pipeline_result"] = result
            st.session_state["active_recipe"] = result.recipe
            st.session_state["last_run_error"] = None
            st.session_state["active_page"] = "Recipe View"
            st.rerun()

        except AWSConfigurationError as exc:
            progress_bar.empty()
            status_note.empty()
            st.session_state["last_run_error"] = str(exc)
            st.error(f"AWS configuration required: {exc}")
        except VideoValidationError as exc:
            progress_bar.empty()
            status_note.empty()
            st.session_state["last_run_error"] = str(exc)
            st.error(f"Video validation failed: {exc}")
        except Exception as exc:
            progress_bar.empty()
            status_note.empty()
            st.session_state["last_run_error"] = str(exc)
            st.error(f"Analysis encountered an unexpected error: {exc}")
