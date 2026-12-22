"""System health, offline AWS config status, read-only verify, and cache routes."""

from __future__ import annotations

import platform

import cv2
import fastapi
from fastapi import APIRouter

from backend.dependencies import get_cache, get_dynamo_service, get_job_store, get_storage
from backend.schemas import CacheClearResponse, SystemHealthResponse
from config.settings import get_settings
from processing.audio_processor import LocalMockAudioProcessor
from services.aws_session import inspect_local_aws_config, verify_sts_identity
from services.bedrock_service import BedrockService
from services.s3_service import S3Service
from utils.pdf_export import detect_unicode_font

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=SystemHealthResponse)
def system_health() -> SystemHealthResponse:
    """Return secret-free system, tool, cache, and AWS readiness diagnostics."""
    settings = get_settings()
    settings.ensure_local_dirs()
    audio_tools = LocalMockAudioProcessor().check_tools()
    aws_report = inspect_local_aws_config(settings)
    cache = get_cache()
    cache_stats = cache.stats()
    storage = get_storage()
    storage_status = (
        storage.status_summary()
        if hasattr(storage, "status_summary")
        else {"active_mode": "local_json", "dynamodb_configured": False, "local_recipe_count": storage.count()}
    )
    dynamo = get_dynamo_service()
    _reg, _bold, font_label = detect_unicode_font()

    guardrails = [
        {"name": "AWS Spending Cap", "value": "$25.00 promotional credit budget (manual AWS Budget alert recommended)"},
        {"name": "Preferred Model", "value": "apac.amazon.nova-lite-v1:0 (ap-south-1 Mumbai; low-cost multimodal)"},
        {"name": "Video Duration Cap", "value": "Default 300s (5 min) configurable per run"},
        {"name": "Frame Extraction Cap", "value": f"{settings.max_extracted_frames} keyframes max, max width {settings.frame_max_width}px"},
        {"name": "Persistent Disk Cache", "value": f"{cache_stats['entries']} cached response(s) ({cache_stats['size_kb']} KB)"},
        {"name": "Idle Infrastructure", "value": "None (zero EC2, RDS, NAT Gateway, or DynamoDB provisioned)"},
    ]

    modules = [
        {"module": "React + Vite + Tailwind Frontend", "implementation": "frontend/ (7 responsive pages)", "status": "Active"},
        {"module": "FastAPI REST Backend", "implementation": "backend/main.py + routers/", "status": "Active"},
        {"module": "OpenCV Video Processor", "implementation": "processing/video_processor.py", "status": "Active"},
        {"module": "Local Mock Audio & Recipe", "implementation": "audio_processor.py + mock_recipe_pipeline.py", "status": "Active (Default)"},
        {"module": "Amazon S3 Handler", "implementation": "services/s3_service.py (AES256 + cleanup)", "status": "Ready" if not aws_report.missing_for_s3 else "Awaiting .env"},
        {"module": "Amazon Transcribe", "implementation": "services/transcribe_service.py (hi-IN + en-IN)", "status": "Ready" if not aws_report.missing_for_transcribe else "Awaiting .env"},
        {"module": "Amazon Bedrock + Vision", "implementation": "services/bedrock_service.py (Converse + cache)", "status": "Ready" if not aws_report.missing_for_bedrock else "Awaiting .env"},
        {"module": "Strands Agents Orchestrator", "implementation": "agents/andaaz_agent.py + tools.py", "status": "Ready" if not aws_report.missing_for_bedrock else "Awaiting .env"},
        {"module": "Amazon DynamoDB", "implementation": "services/dynamodb_service.py (single-table)", "status": "Ready" if dynamo.is_configured else "Awaiting .env (local fallback)"},
        {"module": "AWS Lambda / API Gateway", "implementation": "Not provisioned (FastAPI handles async jobs)", "status": "Deferred (saves cost)"},
        {"module": "Cookbook Storage & PDF", "implementation": "hybrid_storage.py + pdf_export.py", "status": f"Active ({storage_status.get('active_mode', 'local_json')})"},
    ]

    return SystemHealthResponse(
        status="ok",
        app_name="Andaaz Se API",
        version="2.0.0",
        python_version=platform.python_version(),
        opencv_version=cv2.__version__,
        fastapi_version=fastapi.__version__,
        pdf_font=font_label,
        ffmpeg_available=bool(audio_tools["ffmpeg"]),
        ffprobe_available=bool(audio_tools["ffprobe"]),
        cookbook_count=storage.count(),
        recent_jobs_count=get_job_store().count(),
        storage_status=storage_status,
        cache_stats=cache_stats,
        aws_config=aws_report.model_dump(),
        guardrails=guardrails,
        modules=modules,
    )


@router.post("/aws/verify")
def verify_aws_connectivity() -> dict:
    """Explicit user-triggered free read-only checks (STS + S3 head_bucket + Bedrock profiles)."""
    settings = get_settings()
    sts_report = verify_sts_identity(settings)
    result: dict = {"sts": sts_report.model_dump(), "s3": None, "bedrock": None, "dynamodb": None}

    if sts_report.authenticated and not settings.missing_s3_config():
        result["s3"] = S3Service(settings).check_bucket_access()
    if sts_report.authenticated and settings.aws_region:
        result["bedrock"] = BedrockService(settings).check_model_availability()
    dynamo = get_dynamo_service()
    if sts_report.authenticated and dynamo.is_configured:
        result["dynamodb"] = dynamo.check_table_access()
    return result


@router.get("/cache/stats")
def get_cache_stats() -> dict:
    return get_cache().stats()


@router.delete("/cache", response_model=CacheClearResponse)
def clear_cache() -> CacheClearResponse:
    cache = get_cache()
    cleared = cache.clear()
    return CacheClearResponse(cleared=cleared, stats=cache.stats())
