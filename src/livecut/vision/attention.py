"""Attention scoring per camera.

Aggregates face / person / motion signals into a single attention score
for each sampled frame, then returns a time-series per camera.

attention_score = 0.45 * face_score + 0.35 * person_score + 0.20 * motion_score

Public API
----------
score_camera(video_path, fps, detector) -> list[tuple[float, float]]
    Returns [(timestamp, attention_score), ...] for one camera.

score_all_cameras(cam_paths, fps) -> dict[str, list[tuple[float, float]]]
    Returns {cam_name: [(t, score), ...], ...}.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np
from loguru import logger
from tqdm import tqdm

from livecut.vision.detectors import CombinedDetector
from livecut.vision.frames import get_video_duration, sample_frames

# Attention weights
W_FACE = 0.45
W_PERSON = 0.35
W_MOTION = 0.20


class AttentionPoint(NamedTuple):
    time: float
    score: float


def score_camera(
    video_path: str | Path,
    fps: float = 10.0,
    detector: CombinedDetector | None = None,
    w_face: float = W_FACE,
    w_person: float = W_PERSON,
    w_motion: float = W_MOTION,
) -> list[AttentionPoint]:
    """Compute per-frame attention scores for *video_path*.

    Parameters
    ----------
    video_path:
        Path to a single camera video file.
    fps:
        Analysis frame rate.
    detector:
        Pre-initialised :class:`CombinedDetector`.  A new one is created if
        ``None`` — useful when processing a single camera.
    w_face / w_person / w_motion:
        Attention weights (must sum to ≤ 1).  Override via prompt parser.

    Returns
    -------
    List of :class:`AttentionPoint` ``(time_sec, attention_score)``.
    """
    video_path = Path(video_path)
    own_detector = detector is None
    if own_detector:
        detector = CombinedDetector()

    duration = get_video_duration(video_path)
    expected = int(duration * fps)

    scores: list[AttentionPoint] = []
    prev_gray: np.ndarray | None = None

    with tqdm(
        total=expected,
        desc=f"  attention {video_path.name}",
        unit="frame",
        leave=False,
    ) as pbar:
        for t, frame in sample_frames(video_path, fps=fps):
            # ── Motion score ───────────────────────────────────────────────
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if prev_gray is not None and prev_gray.shape == gray.shape:
                diff = cv2.absdiff(gray, prev_gray)
                motion_score = float(diff.mean()) / 255.0
            else:
                motion_score = 0.0
            prev_gray = gray

            # ── Face / person detection ────────────────────────────────────
            det = detector.detect(frame)

            att = (
                w_face * det.face_score
                + w_person * det.person_score
                + w_motion * motion_score
            )
            scores.append(AttentionPoint(time=round(t, 4), score=round(att, 6)))
            pbar.update(1)

    if own_detector:
        detector.close()

    logger.info(
        f"[attention] {video_path.name}  frames={len(scores)}  "
        f"mean_att={np.mean([s.score for s in scores]):.4f}  "
        f"weights=(face={w_face}, person={w_person}, motion={w_motion})"
    )
    return scores


def score_all_cameras(
    cam_paths: list[str | Path],
    fps: float = 10.0,
    w_face: float = W_FACE,
    w_person: float = W_PERSON,
    w_motion: float = W_MOTION,
) -> dict[str, list[AttentionPoint]]:
    """Score every camera sequentially, sharing one detector instance.

    Parameters
    ----------
    cam_paths:
        Ordered list of camera video paths.
    fps:
        Analysis frame rate.

    Returns
    -------
    ``{cam_name: [AttentionPoint, ...], ...}``
    """
    detector = CombinedDetector()
    result: dict[str, list[AttentionPoint]] = {}
    try:
        for p in cam_paths:
            name = Path(p).stem
            logger.info(f"[attention] Scoring camera: {name}")
            result[name] = score_camera(
                p, fps=fps, detector=detector,
                w_face=w_face, w_person=w_person, w_motion=w_motion,
            )
    finally:
        detector.close()
    return result


def attention_at(series: list[AttentionPoint], t: float) -> float:
    """Linearly interpolate the attention score at time *t*."""
    if not series:
        return 0.0
    times = np.asarray([p.time for p in series])
    values = np.asarray([p.score for p in series])
    return float(np.interp(t, times, values))
