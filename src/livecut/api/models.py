"""Pydantic models for API request / response schemas."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── Job status ─────────────────────────────────────────────────────────────

class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class PipelineStage(str, Enum):
    UPLOAD = "upload"
    BEAT = "beat"
    VISION = "vision"
    DECISION = "decision"
    RENDER = "render"
    DONE = "done"


# ── Editing params (from UI / prompt) ──────────────────────────────────────

class EditingParams(BaseModel):
    min_shot_sec: float = Field(1.2, ge=0.3, le=10.0)
    max_shot_sec: float = Field(4.0, ge=1.0, le=30.0)
    high_energy_threshold: float = Field(0.65, ge=0.0, le=1.0)
    low_energy_threshold: float = Field(0.35, ge=0.0, le=1.0)
    analysis_fps: float = Field(10.0, ge=1.0, le=30.0)
    prompt: str = Field("", description="Natural language editing instructions")


# ── Job create ─────────────────────────────────────────────────────────────

class JobCreateResponse(BaseModel):
    job_id: str
    status: JobStatus = JobStatus.PENDING
    message: str = "Job created. Use /ws/{job_id} for real-time progress."


# ── Job status response ────────────────────────────────────────────────────

class ProgressEvent(BaseModel):
    stage: PipelineStage
    percent: int = Field(0, ge=0, le=100)
    message: str = ""


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    stage: PipelineStage | None = None
    percent: int = 0
    message: str = ""
    error: str | None = None
    segments_count: int | None = None
    bpm: float | None = None
    params: EditingParams | None = None


# ── Timeline response ──────────────────────────────────────────────────────

class SegmentOut(BaseModel):
    start: float
    end: float
    camera: str
    reason: str
    effects: list[str]


class TimelineResponse(BaseModel):
    job_id: str
    bpm: float | None
    total_duration: float | None
    segments: list[SegmentOut]
    params: dict[str, Any]


# ── WebSocket message ──────────────────────────────────────────────────────

class WsMessage(BaseModel):
    type: str           # "progress" | "done" | "error"
    stage: str = ""
    percent: int = 0
    message: str = ""
    error: str = ""
