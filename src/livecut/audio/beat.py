"""Beat tracking and onset detection via librosa.

Public API
----------
estimate_bpm_and_beats(audio_path, sr) -> dict
    Returns bpm, beat_times, onset_times.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

import librosa
import numpy as np
from loguru import logger
from scipy.signal import find_peaks


class BeatResult(TypedDict):
    bpm: float
    beat_times: list[float]
    onset_times: list[float]


def estimate_bpm_and_beats(
    audio_path: str | Path,
    sr: int = 22050,
    *,
    onset_delta: float = 0.07,
    onset_pre_max: int = 3,
    onset_post_max: int = 3,
    onset_pre_avg: int = 3,
    onset_post_avg: int = 5,
) -> BeatResult:
    """Analyse *audio_path* and return BPM, beat times, and onset times.

    Parameters
    ----------
    audio_path:
        Path to the WAV (or any audio format librosa can open).
    sr:
        Target sample rate used during loading.
    onset_delta:
        Minimum height threshold passed to :func:`scipy.signal.find_peaks`
        after normalisation.  Tune to taste; 0.07 works well for live rock.
    onset_pre_max / onset_post_max:
        Peak-picking window sizes (frames) for onset_strength.
    onset_pre_avg / onset_post_avg:
        Averaging window sizes (frames) for onset_strength.

    Returns
    -------
    dict with keys: ``bpm`` (float), ``beat_times`` (list[float]),
    ``onset_times`` (list[float]).
    """
    audio_path = Path(audio_path)
    logger.info(f"[beat] Loading audio: {audio_path}")

    y, sr = librosa.load(str(audio_path), sr=sr, mono=True)
    duration = librosa.get_duration(y=y, sr=sr)
    logger.debug(f"[beat] Duration={duration:.2f}s  sr={sr}")

    # ── Beat tracking ──────────────────────────────────────────────────────
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, units="frames")
    bpm: float = float(np.round(float(tempo), 2))
    beat_times: list[float] = [round(t, 4) for t in librosa.frames_to_time(beat_frames, sr=sr).tolist()]
    logger.info(f"[beat] BPM={bpm}  beats={len(beat_times)}")

    # ── Onset detection ────────────────────────────────────────────────────
    hop_length = 512
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_length)

    # Normalise to [0, 1] for reproducible threshold
    env_max = onset_env.max()
    if env_max > 0:
        onset_env_norm = onset_env / env_max
    else:
        onset_env_norm = onset_env

    peak_indices, _ = find_peaks(
        onset_env_norm,
        height=onset_delta,
        distance=max(1, int(onset_pre_max + onset_post_max)),
    )
    onset_times: list[float] = [
        round(t, 4)
        for t in librosa.frames_to_time(peak_indices, sr=sr, hop_length=hop_length).tolist()
    ]
    logger.info(f"[beat] Onsets detected: {len(onset_times)}")

    return BeatResult(bpm=bpm, beat_times=beat_times, onset_times=onset_times)


# ── Quick self-test ────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m livecut.audio.beat <audio.wav>")
        sys.exit(1)

    result = estimate_bpm_and_beats(sys.argv[1])
    print(f"BPM: {result['bpm']}")
    print(f"Beat times (first 10): {result['beat_times'][:10]}")
    print(f"Onset times (first 10): {result['onset_times'][:10]}")
