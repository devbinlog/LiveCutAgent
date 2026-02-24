"""Face and person detectors with graceful fallback.

Strategy (in order of preference):
1. MediaPipe Face Detection   → face bounding boxes
2. OpenCV Haar Cascade        → face bounding boxes (fallback)
3. OpenCV HOG People Detector → person bounding boxes

All detectors return normalised scores in [0, 1].
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from loguru import logger

# ── MediaPipe optional import ──────────────────────────────────────────────
try:
    import mediapipe as mp

    _MP_AVAILABLE = True
except ImportError:
    _MP_AVAILABLE = False
    logger.warning("[detectors] mediapipe not installed — falling back to Haar cascade")


@dataclass
class DetectionResult:
    face_score: float = 0.0    # 0–1: fraction of frame area occupied by faces
    person_score: float = 0.0  # 0–1: fraction of frame area occupied by persons
    face_count: int = 0
    person_count: int = 0


# ── Face detectors ─────────────────────────────────────────────────────────

class MediaPipeFaceDetector:
    """Thin wrapper around MediaPipe Face Detection (model_selection=0/1)."""

    def __init__(self, min_detection_confidence: float = 0.5) -> None:
        if not _MP_AVAILABLE:
            raise RuntimeError("mediapipe is not installed")
        self._face_detection = mp.solutions.face_detection.FaceDetection(
            model_selection=1,
            min_detection_confidence=min_detection_confidence,
        )
        logger.debug("[detectors] MediaPipe FaceDetector initialised")

    def detect(self, frame_bgr: np.ndarray) -> tuple[int, float]:
        """Return ``(face_count, face_area_fraction)``."""
        h, w = frame_bgr.shape[:2]
        frame_area = h * w
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        results = self._face_detection.process(rgb)
        if not results.detections:
            return 0, 0.0
        total_area = 0.0
        for det in results.detections:
            bb = det.location_data.relative_bounding_box
            box_area = max(0.0, bb.width * bb.height) * frame_area
            total_area += box_area
        score = min(1.0, total_area / frame_area * 5)  # amplify small faces
        return len(results.detections), round(score, 4)

    def close(self) -> None:
        self._face_detection.close()


class HaarFaceDetector:
    """OpenCV Haar Cascade face detector."""

    def __init__(self) -> None:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self._cascade = cv2.CascadeClassifier(cascade_path)
        if self._cascade.empty():
            raise RuntimeError(f"Cannot load Haar cascade from {cascade_path}")
        logger.debug("[detectors] Haar FaceDetector initialised")

    def detect(self, frame_bgr: np.ndarray) -> tuple[int, float]:
        """Return ``(face_count, face_area_fraction)``."""
        h, w = frame_bgr.shape[:2]
        frame_area = h * w
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        faces = self._cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
        )
        if not isinstance(faces, np.ndarray) or len(faces) == 0:
            return 0, 0.0
        total_area = sum(int(fw) * int(fh) for _, _, fw, fh in faces)
        score = min(1.0, total_area / frame_area * 5)
        return len(faces), round(score, 4)


# ── Person detector ────────────────────────────────────────────────────────

class HOGPersonDetector:
    """OpenCV HOG + SVM person detector."""

    def __init__(self) -> None:
        self._hog = cv2.HOGDescriptor()
        self._hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        logger.debug("[detectors] HOG PersonDetector initialised")

    def detect(self, frame_bgr: np.ndarray) -> tuple[int, float]:
        """Return ``(person_count, person_area_fraction)``."""
        h, w = frame_bgr.shape[:2]
        frame_area = h * w
        # Resize for speed; HOG works best around 640 wide
        scale = min(1.0, 640 / max(w, 1))
        small = cv2.resize(frame_bgr, (int(w * scale), int(h * scale)))
        rects, _ = self._hog.detectMultiScale(
            small, winStride=(8, 8), padding=(4, 4), scale=1.05
        )
        if not isinstance(rects, np.ndarray) or len(rects) == 0:
            return 0, 0.0
        total_area = sum(int(rw) * int(rh) for _, _, rw, rh in rects) / (scale ** 2)
        score = min(1.0, total_area / frame_area * 3)
        return len(rects), round(score, 4)


# ── Combined detector facade ───────────────────────────────────────────────

@dataclass
class CombinedDetector:
    """Auto-selects best available detectors and exposes a single ``detect()``."""

    _face_det: MediaPipeFaceDetector | HaarFaceDetector = field(init=False)
    _person_det: HOGPersonDetector = field(init=False)

    def __post_init__(self) -> None:
        # Face detector
        if _MP_AVAILABLE:
            try:
                self._face_det = MediaPipeFaceDetector()
            except Exception as exc:
                logger.warning(f"[detectors] MediaPipe init failed ({exc}), using Haar")
                self._face_det = HaarFaceDetector()
        else:
            self._face_det = HaarFaceDetector()

        # Person detector
        self._person_det = HOGPersonDetector()

    def detect(self, frame_bgr: np.ndarray) -> DetectionResult:
        """Run both detectors and return a combined :class:`DetectionResult`."""
        try:
            face_count, face_score = self._face_det.detect(frame_bgr)
        except Exception as exc:
            logger.debug(f"[detectors] face detect error: {exc}")
            face_count, face_score = 0, 0.0

        try:
            person_count, person_score = self._person_det.detect(frame_bgr)
        except Exception as exc:
            logger.debug(f"[detectors] person detect error: {exc}")
            person_count, person_score = 0, 0.0

        return DetectionResult(
            face_score=face_score,
            person_score=person_score,
            face_count=face_count,
            person_count=person_count,
        )

    def close(self) -> None:
        if hasattr(self._face_det, "close"):
            self._face_det.close()  # type: ignore[union-attr]
