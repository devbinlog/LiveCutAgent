"""Job CRUD routes.

POST  /api/jobs              — upload files + params → create job + start pipeline
GET   /api/jobs/{job_id}     — job status + progress
GET   /api/jobs/{job_id}/timeline  — segments JSON
GET   /api/jobs/{job_id}/download/video    — stream rendered.mp4
GET   /api/jobs/{job_id}/download/timeline — stream timeline.json
DELETE /api/jobs/{job_id}    — remove job + files
"""

from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from livecut.api.job_store import job_store
from livecut.api.models import (
    EditingParams,
    JobCreateResponse,
    JobStatus,
    JobStatusResponse,
    PipelineStage,
    SegmentOut,
    TimelineResponse,
)
from livecut.api.pipeline_runner import run_pipeline_job
from livecut.config import settings

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

# Thread pool for pipeline execution (one job = one thread)
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="livecut-job")

UPLOAD_ROOT = Path("data/uploads")
RUNS_ROOT = Path("data/runs")


def _save_upload(upload: UploadFile, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as fh:
        shutil.copyfileobj(upload.file, fh)
    return dest


# ── POST /api/jobs ─────────────────────────────────────────────────────────

@router.post("", response_model=JobCreateResponse, status_code=202)
async def create_job(
    cams: list[UploadFile],
    audio: UploadFile,
    prompt: str = Form(""),
    min_shot_sec: float = Form(1.2),
    max_shot_sec: float = Form(4.0),
    high_energy_threshold: float = Form(0.65),
    low_energy_threshold: float = Form(0.35),
    analysis_fps: float = Form(10.0),
) -> JobCreateResponse:
    """Upload camera files + audio, start the pipeline, return job_id."""

    # Validate
    if not cams:
        raise HTTPException(status_code=422, detail="At least one camera file required")
    allowed_video = {".mp4", ".mov", ".avi", ".mkv"}
    allowed_audio = {".wav", ".mp3", ".aac", ".flac"}
    for cam in cams:
        ext = Path(cam.filename or "").suffix.lower()
        if ext not in allowed_video:
            raise HTTPException(status_code=422, detail=f"Unsupported video format: {ext}")
    audio_ext = Path(audio.filename or "").suffix.lower()
    if audio_ext not in allowed_audio:
        raise HTTPException(status_code=422, detail=f"Unsupported audio format: {audio_ext}")

    # Create job
    record = job_store.create(work_dir=RUNS_ROOT / "placeholder")

    job_dir = RUNS_ROOT / record.job_id
    upload_dir = UPLOAD_ROOT / record.job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    upload_dir.mkdir(parents=True, exist_ok=True)
    record.work_dir = job_dir

    # Save uploaded files
    cam_paths: list[Path] = []
    for cam in cams:
        fname = Path(cam.filename or f"cam_{len(cam_paths)}.mp4").name
        dest = _save_upload(cam, upload_dir / fname)
        cam_paths.append(dest)
        logger.info(f"[jobs] Saved cam: {dest}  size={dest.stat().st_size} bytes")

    audio_fname = Path(audio.filename or "audio.wav").name
    audio_path = _save_upload(audio, upload_dir / audio_fname)
    logger.info(f"[jobs] Saved audio: {audio_path}  size={audio_path.stat().st_size} bytes")

    record.cam_paths = cam_paths
    record.audio_path = audio_path

    params = EditingParams(
        min_shot_sec=min_shot_sec,
        max_shot_sec=max_shot_sec,
        high_energy_threshold=high_energy_threshold,
        low_energy_threshold=low_energy_threshold,
        analysis_fps=analysis_fps,
        prompt=prompt,
    )
    record.params = params.model_dump()

    # Prompt → params override (handled by AI agent layer, applied before run)
    from livecut.agent.prompt_parser import apply_prompt_overrides
    record.params = apply_prompt_overrides(record.params, prompt)

    # Launch pipeline in background thread
    _executor.submit(
        run_pipeline_job,
        record.job_id,
        cam_paths,
        audio_path,
        job_dir,
        record.params,
    )
    logger.info(f"[jobs] Created job {record.job_id}  cams={len(cam_paths)}")

    return JobCreateResponse(job_id=record.job_id)


# ── GET /api/jobs/{job_id} ─────────────────────────────────────────────────

@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str) -> JobStatusResponse:
    record = job_store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobStatusResponse(
        job_id=record.job_id,
        status=record.status,
        stage=record.stage,
        percent=record.percent,
        message=record.message,
        error=record.error or None,
        segments_count=len(record.segments) if record.segments else None,
        bpm=record.bpm,
    )


# ── GET /api/jobs/{job_id}/timeline ───────────────────────────────────────

@router.get("/{job_id}/timeline", response_model=TimelineResponse)
async def get_timeline(job_id: str) -> TimelineResponse:
    record = job_store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if record.status not in (JobStatus.DONE,):
        raise HTTPException(status_code=409, detail=f"Job not done yet (status={record.status})")
    return TimelineResponse(
        job_id=job_id,
        bpm=record.bpm,
        total_duration=(record.segments[-1]["end"] if record.segments else None),
        segments=[SegmentOut(**s) for s in record.segments],
        params=record.params,
    )


# ── GET /api/jobs/{job_id}/download/video ─────────────────────────────────

@router.get("/{job_id}/download/video")
async def download_video(job_id: str) -> FileResponse:
    record = job_store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found")
    video_path = record.work_dir / "rendered.mp4"
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Rendered video not found")
    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename=f"livecut_{job_id[:8]}.mp4",
    )


# ── GET /api/jobs/{job_id}/download/timeline ──────────────────────────────

@router.get("/{job_id}/download/timeline")
async def download_timeline(job_id: str) -> FileResponse:
    record = job_store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found")
    timeline_path = record.work_dir / "timeline.json"
    if not timeline_path.exists():
        raise HTTPException(status_code=404, detail="timeline.json not found")
    return FileResponse(
        path=str(timeline_path),
        media_type="application/json",
        filename=f"timeline_{job_id[:8]}.json",
    )


# ── DELETE /api/jobs/{job_id} ─────────────────────────────────────────────

@router.delete("/{job_id}", status_code=204)
async def delete_job(job_id: str) -> None:
    record = job_store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if record.status == JobStatus.RUNNING:
        raise HTTPException(status_code=409, detail="Cannot delete a running job")
    # Remove files
    for d in (record.work_dir, UPLOAD_ROOT / job_id):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    logger.info(f"[jobs] Deleted job {job_id}")
