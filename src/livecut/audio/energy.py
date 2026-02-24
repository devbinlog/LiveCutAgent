"""Short-time energy curve computation.

Public API
----------
compute_energy_curve(audio_path, sr, window_sec) -> EnergyCurve
    Returns times array and normalised RMS energy values.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

import librosa
import numpy as np
from loguru import logger


class EnergyCurve(TypedDict):
    times: list[float]
    values: list[float]   # normalised to [0, 1]


def compute_energy_curve(
    audio_path: str | Path,
    sr: int = 22050,
    window_sec: float = 0.5,
) -> EnergyCurve:
    """Compute a short-time RMS energy curve for *audio_path*.

    Parameters
    ----------
    audio_path:
        Path to the WAV file.
    sr:
        Target sample rate.
    window_sec:
        Analysis window length in seconds.  Longer = smoother.

    Returns
    -------
    ``EnergyCurve`` dict with:
    - ``times``: centre time of each frame (seconds).
    - ``values``: RMS energy, normalised to [0, 1].
    """
    audio_path = Path(audio_path)
    logger.info(f"[energy] Loading audio: {audio_path}  window={window_sec}s")

    y, sr = librosa.load(str(audio_path), sr=sr, mono=True)

    frame_length = int(window_sec * sr)
    hop_length = frame_length // 2   # 50 % overlap

    rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)[0]
    times_arr = librosa.frames_to_time(
        np.arange(len(rms)), sr=sr, hop_length=hop_length
    )

    # Normalise
    rms_max = rms.max()
    if rms_max > 0:
        rms_norm = rms / rms_max
    else:
        rms_norm = rms

    times: list[float] = [round(float(t), 4) for t in times_arr.tolist()]
    values: list[float] = [round(float(v), 6) for v in rms_norm.tolist()]

    logger.debug(f"[energy] frames={len(times)}  peak_at={times[int(np.argmax(rms_norm))]:.2f}s")
    return EnergyCurve(times=times, values=values)


def energy_at(curve: EnergyCurve, t: float) -> float:
    """Return the interpolated energy value at time *t* seconds."""
    if not curve["times"]:
        return 0.0
    times = np.asarray(curve["times"])
    values = np.asarray(curve["values"])
    return float(np.interp(t, times, values))


# ── Quick self-test ────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m livecut.audio.energy <audio.wav>")
        sys.exit(1)

    curve = compute_energy_curve(sys.argv[1])
    arr = np.asarray(curve["values"])
    print(f"Frames: {len(curve['times'])}")
    print(f"Energy  min={arr.min():.4f}  mean={arr.mean():.4f}  max={arr.max():.4f}")
