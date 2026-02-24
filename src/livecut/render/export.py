"""Package all run artefacts into the output directory.

Writes:
- timeline.json
- rendered.mp4  (via ffmpeg module)
- livecut.log   (handled by cli / loguru sink)
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from loguru import logger

from livecut.render.ffmpeg import render_segments
from livecut.render.timeline import build_timeline, save_timeline


def export_run(
    segments: list[dict],
    cam_paths: list[str | Path],
    audio_path: str | Path,
    out_dir: str | Path,
    params: dict[str, Any] | None = None,
    keep_temp: bool = False,
    render: bool = True,
) -> dict[str, Path]:
    """Save all artefacts from a pipeline run.

    Parameters
    ----------
    segments:
        Planned segments from :func:`livecut.decision.planner.plan_timeline`.
    cam_paths:
        Ordered camera video paths (same order as used in pipeline).
    audio_path:
        Master audio file.
    out_dir:
        Root output directory.
    params:
        Pipeline run parameters to embed in timeline.json.
    keep_temp:
        Passed through to :func:`livecut.render.ffmpeg.render_segments`.
    render:
        Whether to actually run FFmpeg.  Set to ``False`` for dry-runs / tests.

    Returns
    -------
    ``{"timeline": Path, "video": Path | None}``
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cam_paths = [Path(p) for p in cam_paths]

    # ── Timeline JSON ──────────────────────────────────────────────────────
    timeline = build_timeline(
        segments=segments,
        audio_path=audio_path,
        cam_paths=cam_paths,
        params=params,
    )
    timeline_path = save_timeline(timeline, out_dir / "timeline.json")

    # ── Render ─────────────────────────────────────────────────────────────
    video_path: Path | None = None
    if render:
        cam_name_map = {p.stem: p for p in cam_paths}
        try:
            video_path = render_segments(
                segments=segments,
                cam_path_map=cam_name_map,
                audio_path=audio_path,
                out_dir=out_dir,
                keep_temp=keep_temp,
            )
        except Exception as exc:
            logger.error(f"[export] Render failed: {exc}")
            raise

    logger.info(f"[export] Artefacts written to: {out_dir}")
    return {"timeline": timeline_path, "video": video_path}
