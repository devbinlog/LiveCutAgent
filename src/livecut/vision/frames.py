"""Frame sampler: yields (timestamp_sec, frame_bgr) from a video at analysis_fps.

Public API
----------
sample_frames(video_path, fps) -> Generator[(float, np.ndarray)]
    Lazy generator — safe for long videos.
"""

from __future__ import annotations

from pathlib import Path
from typing import Generator

import cv2
import numpy as np
from loguru import logger


def sample_frames(
    video_path: str | Path,
    fps: float = 10.0,
) -> Generator[tuple[float, np.ndarray], None, None]:
    """Yield ``(timestamp_seconds, bgr_frame)`` sampled at *fps* from *video_path*.

    Parameters
    ----------
    video_path:
        Path to the video file (any format OpenCV can open).
    fps:
        Target sampling rate.  Must be ≤ the native video FPS; if higher,
        native FPS is used instead.

    Yields
    ------
    tuple of (timestamp in seconds, BGR numpy array)
    """
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    native_fps: float = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames: int = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration: float = total_frames / native_fps

    effective_fps = min(fps, native_fps)
    frame_interval = int(round(native_fps / effective_fps))
    expected_samples = int(duration * effective_fps)

    logger.info(
        f"[frames] {video_path.name}  native={native_fps:.1f}fps  "
        f"sample={effective_fps:.1f}fps  interval={frame_interval}  "
        f"~{expected_samples} frames  duration={duration:.1f}s"
    )

    frame_idx = 0
    sampled = 0
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if frame_idx % frame_interval == 0:
                timestamp = frame_idx / native_fps
                yield timestamp, frame
                sampled += 1
            frame_idx += 1
    finally:
        cap.release()

    logger.debug(f"[frames] {video_path.name} → {sampled} frames sampled")


def get_video_duration(video_path: str | Path) -> float:
    """Return the duration of *video_path* in seconds without reading all frames."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    return n_frames / fps
