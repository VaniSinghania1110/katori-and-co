"""FastAPI application entry point for Andaaz Se (Phase 2: React + FastAPI).

Run locally with:
    .\\.venv\\Scripts\\python.exe -m uvicorn backend.main:app --reload --port 8000
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.routers import analyze, auth, recipes, system
from config.settings import get_settings
from utils.logging_utils import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_local_dirs()
    logger.info("Andaaz Se FastAPI backend initialized (frames dir: %s)", settings.frames_dir)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    settings.ensure_local_dirs()

    app = FastAPI(
        title="Andaaz Se API",
        description=(
            "Preserving traditional family cooking instructions with transparent separation "
            "between original audio/video evidence and AI-generated guidance."
        ),
        version="2.0.0",
        lifespan=lifespan,
    )

    raw_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    )
    allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled backend exception: %s", exc)
        return JSONResponse(status_code=500, content={"detail": f"Internal server error: {exc}"})

    # Serve extracted OpenCV JPEG keyframes cleanly to the React frontend
    settings.frames_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/media/frames", StaticFiles(directory=str(settings.frames_dir)), name="frames")

    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(recipes.router)
    app.include_router(analyze.router)

    @app.get("/", tags=["root"])
    def root() -> dict:
        return {
            "app": "Andaaz Se API",
            "version": "2.0.0",
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
