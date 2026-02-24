"""Timeline JSON serialisation and deserialisation.

Schema
------
{
  "version": "1.0",
  "created_at": "ISO8601",
  "audio": "audio.wav",
  "cameras": ["cam01", "cam02"],
  "params": { ... },
  "segments": [
    {"start": 0.0, "end": 1.25, "camera": "cam01", "reason": "beat", "effects": []}
  ]
}
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from loguru import logger


TIMELINE_VERSION = "1.0"


def build_timeline(
    segments: list[dict],
    audio_path: str | Path,
    cam_paths: list[str | Path],
    params: dict[str, Any] | None = None,
) -> dict:
    """Construct a timeline dict ready for JSON serialisation."""
    return {
        "version": TIMELINE_VERSION,
        "created_at": datetime.now(tz=timezone.utc).isoformat(),
        "audio": str(audio_path),
        "cameras": [str(p) for p in cam_paths],
        "params": params or {},
        "segments": segments,
    }


def save_timeline(timeline: dict, path: str | Path) -> Path:
    """Write *timeline* dict as pretty-printed JSON to *path*."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(timeline, fh, indent=2, ensure_ascii=False)
    logger.info(f"[timeline] Saved: {path}  segments={len(timeline.get('segments', []))}")
    return path


def load_timeline(path: str | Path) -> dict:
    """Load and return a timeline dict from a JSON file."""
    path = Path(path)
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    logger.info(f"[timeline] Loaded: {path}  segments={len(data.get('segments', []))}")
    return data
