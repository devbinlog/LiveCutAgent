"""FastAPI application factory."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from livecut.api.routes import jobs, ws

# Max upload size per file: 4 GB
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(4 * 1024 ** 3)))

# Allowed frontend origins (extend via ALLOWED_ORIGINS env, comma-separated)
_EXTRA_ORIGINS = [o for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o]
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:3100",   # livecut frontend
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3100",
    *_EXTRA_ORIGINS,
]


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    for d in ("data/uploads", "data/runs", "data/logs"):
        os.makedirs(d, exist_ok=True)
    logger.info(f"LiveCut Agent API started  origins={ALLOWED_ORIGINS}")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="LiveCut Agent API",
        description="Multicam band-performance automatic cut editing",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Upload size guard (returns 413 before reading the body) ───────────
    @app.middleware("http")
    async def limit_upload_size(request: Request, call_next):
        if request.method == "POST":
            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > MAX_UPLOAD_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Upload too large (max {MAX_UPLOAD_BYTES // 1024**2} MB)"},
                )
        return await call_next(request)

    # ── Routes ────────────────────────────────────────────────────────────
    app.include_router(jobs.router)
    app.include_router(ws.router)

    @app.get("/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok", "service": "livecut-agent"}

    return app


app = create_app()
