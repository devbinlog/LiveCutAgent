"""Background pipeline runner with per-stage progress callbacks.

Runs the livecut pipeline in a thread pool executor and pushes progress
events to the job_store so WebSocket clients can track them.
"""

from __future__ import annotations

import traceback
from pathlib import Path
from typing import Any

from loguru import logger

from livecut.api.job_store import JobStore, job_store
from livecut.api.models import JobStatus, PipelineStage, WsMessage
from livecut.audio.beat import estimate_bpm_and_beats
from livecut.audio.energy import compute_energy_curve
from livecut.config import settings
from livecut.decision.planner import plan_timeline
from livecut.decision.rules import EditingRules
from livecut.render.export import export_run
from livecut.vision.attention import W_FACE, W_MOTION, W_PERSON, score_camera
from livecut.vision.detectors import CombinedDetector
from livecut.vision.frames import get_video_duration


def _push(store: JobStore, job_id: str, stage: PipelineStage, percent: int, msg: str) -> None:
    store.update(job_id, stage=stage, percent=percent, message=msg)
    store.notify(
        job_id,
        WsMessage(type="progress", stage=stage.value, percent=percent, message=msg).model_dump(),
    )


def run_pipeline_job(
    job_id: str,
    cam_paths: list[Path],
    audio_path: Path,
    out_dir: Path,
    params: dict[str, Any],
) -> None:
    """Execute the full pipeline synchronously (call from a thread/executor).

    Progress is pushed to ``job_store`` at each stage boundary.
    """
    store = job_store
    store.update(job_id, status=JobStatus.RUNNING, stage=PipelineStage.BEAT, percent=0)
    cam_names = [p.stem for p in cam_paths]

    try:
        # ── Stage 1: Audio Beat Analysis (0–20%) ──────────────────────────
        _push(store, job_id, PipelineStage.BEAT, 5, "Analysing audio beats…")
        beat_result = estimate_bpm_and_beats(audio_path, sr=settings.audio_sr)
        _push(store, job_id, PipelineStage.BEAT, 15, f"BPM={beat_result['bpm']}  beats={len(beat_result['beat_times'])}")
        energy_curve = compute_energy_curve(audio_path, sr=settings.audio_sr)
        _push(store, job_id, PipelineStage.BEAT, 20, "Audio analysis complete")

        # ── Stage 2: Visual Attention (20–55%) ────────────────────────────
        # Pull prompt-derived vision weights (fallback to defaults)
        w_face   = float(params.get("w_face",   W_FACE))
        w_person = float(params.get("w_person", W_PERSON))
        w_motion = float(params.get("w_motion", W_MOTION))
        logger.info(f"[runner] Vision weights: face={w_face} person={w_person} motion={w_motion}")

        _push(store, job_id, PipelineStage.VISION, 22, f"Scoring {len(cam_paths)} camera(s)…")
        attention_scores: dict = {}
        detector = CombinedDetector()
        try:
            for i, cam_path in enumerate(cam_paths):
                pct_start = 22 + int(i / len(cam_paths) * 30)
                _push(store, job_id, PipelineStage.VISION, pct_start, f"Vision: {cam_path.name}")
                attention_scores[cam_path.stem] = score_camera(
                    cam_path,
                    fps=params.get("analysis_fps", settings.analysis_fps),
                    detector=detector,
                    w_face=w_face,
                    w_person=w_person,
                    w_motion=w_motion,
                )
        finally:
            detector.close()
        _push(store, job_id, PipelineStage.VISION, 55, "Vision analysis complete")

        # ── Stage 3: Decision Planning (55–65%) ───────────────────────────
        _push(store, job_id, PipelineStage.DECISION, 57, "Planning timeline…")
        rules = EditingRules(
            min_shot_sec=params.get("min_shot_sec", settings.min_shot_sec),
            max_shot_sec=params.get("max_shot_sec", settings.max_shot_sec),
            high_energy_threshold=params.get("high_energy_threshold", settings.high_energy_threshold),
            low_energy_threshold=params.get("low_energy_threshold", settings.low_energy_threshold),
        )
        total_duration = max(get_video_duration(p) for p in cam_paths)
        segments = plan_timeline(
            beat_times=beat_result["beat_times"],
            onset_times=beat_result["onset_times"],
            energy_curve=energy_curve,
            attention_scores_per_cam=attention_scores,
            cam_names=cam_names,
            rules=rules,
            total_duration=total_duration,
        )
        record = store.require(job_id)
        record.segments = segments
        record.bpm = beat_result["bpm"]
        _push(store, job_id, PipelineStage.DECISION, 65, f"{len(segments)} segments planned")

        # ── Stage 4: Render (65–98%) ──────────────────────────────────────
        _push(store, job_id, PipelineStage.RENDER, 67, "Rendering video…")
        run_params = {
            "bpm": beat_result["bpm"],
            **params,
        }
        export_run(
            segments=segments,
            cam_paths=cam_paths,
            audio_path=audio_path,
            out_dir=out_dir,
            params=run_params,
            keep_temp=False,
            render=True,
        )
        _push(store, job_id, PipelineStage.RENDER, 98, "Render complete")

        # ── Done ──────────────────────────────────────────────────────────
        store.update(job_id, status=JobStatus.DONE, stage=PipelineStage.DONE, percent=100, message="Done")
        store.notify(
            job_id,
            WsMessage(type="done", stage="done", percent=100, message="Pipeline complete").model_dump(),
        )
        logger.success(f"[runner] Job {job_id} DONE")

    except Exception as exc:
        err = traceback.format_exc()
        logger.error(f"[runner] Job {job_id} FAILED: {exc}\n{err}")
        store.update(job_id, status=JobStatus.FAILED, error=str(exc), message="Pipeline failed")
        store.notify(
            job_id,
            WsMessage(type="error", stage="", percent=0, error=str(exc)).model_dump(),
        )
