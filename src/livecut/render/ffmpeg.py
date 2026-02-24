"""FFmpeg-based video rendering.

Workflow
--------
1. For each segment, extract a clip from the corresponding camera file.
2. Write a concat-demuxer list file.
3. Concatenate clips into an intermediate MP4 (no audio).
4. Overlay the master audio track onto the intermediate video.

All subprocess calls are logged; non-zero return codes raise RuntimeError.
"""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path
from typing import Any

from loguru import logger

from livecut.config import settings


# ── Internal helpers ───────────────────────────────────────────────────────

def _run(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run an FFmpeg command, log it, and optionally raise on failure."""
    cmd_str = shlex.join(cmd)
    logger.debug(f"[ffmpeg] $ {cmd_str}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error(f"[ffmpeg] FAILED (rc={result.returncode})\n{result.stderr[-2000:]}")
        if check:
            raise RuntimeError(
                f"FFmpeg exited with code {result.returncode}.\nCmd: {cmd_str}\n"
                f"Stderr: {result.stderr[-1000:]}"
            )
    return result


def _extract_clip(
    src: str | Path,
    start: float,
    end: float,
    dest: str | Path,
    preset: str = settings.ffmpeg_preset,
    crf: int = settings.ffmpeg_crf,
) -> Path:
    """Extract [start, end] from *src* into *dest* (re-encoded, no audio)."""
    duration = round(end - start, 6)
    cmd = [
        settings.ffmpeg_bin, "-y",
        "-ss", str(start),
        "-i", str(src),
        "-t", str(duration),
        "-c:v", "libx264",
        "-preset", preset,
        "-crf", str(crf),
        "-an",              # strip audio — master audio added later
        "-avoid_negative_ts", "make_zero",
        str(dest),
    ]
    _run(cmd)
    return Path(dest)


def _concat_clips(clip_paths: list[Path], dest: Path) -> Path:
    """Concatenate *clip_paths* into *dest* using the concat demuxer."""
    list_file = dest.parent / "concat_list.txt"
    with open(list_file, "w", encoding="utf-8") as fh:
        for p in clip_paths:
            fh.write(f"file '{p.resolve()}'\n")

    cmd = [
        settings.ffmpeg_bin, "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(dest),
    ]
    _run(cmd)
    return dest


def _add_audio(video_path: Path, audio_path: str | Path, dest: Path) -> Path:
    """Overlay *audio_path* onto *video_path* and write to *dest*."""
    cmd = [
        settings.ffmpeg_bin, "-y",
        "-i", str(video_path),
        "-i", str(audio_path),
        "-map", "0:v",
        "-map", "1:a",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(dest),
    ]
    _run(cmd)
    return dest


# ── Public API ─────────────────────────────────────────────────────────────

def render_segments(
    segments: list[dict[str, Any]],
    cam_path_map: dict[str, str | Path],
    audio_path: str | Path,
    out_dir: Path,
    keep_temp: bool = settings.keep_temp_files,
) -> Path:
    """Render *segments* into a final MP4 file.

    Parameters
    ----------
    segments:
        List of segment dicts (from :func:`livecut.decision.planner.plan_timeline`).
    cam_path_map:
        Mapping from camera name to video file path.
    audio_path:
        Master audio WAV to overlay on the final video.
    out_dir:
        Output directory; temp files placed in ``out_dir/temp/``.
    keep_temp:
        If ``False``, temp clips and concat list are deleted after render.

    Returns
    -------
    Path to ``rendered.mp4``.
    """
    temp_dir = out_dir / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)

    clip_paths: list[Path] = []
    logger.info(f"[ffmpeg] Extracting {len(segments)} clips …")

    for i, seg in enumerate(segments):
        cam = seg["camera"]
        src = cam_path_map.get(cam)
        if src is None:
            raise KeyError(f"No video file mapped for camera '{cam}'")
        clip_dest = temp_dir / f"clip_{i:05d}.mp4"
        logger.debug(f"[ffmpeg] clip {i:04d}  cam={cam}  {seg['start']:.3f}→{seg['end']:.3f}s")
        _extract_clip(src, seg["start"], seg["end"], clip_dest)
        clip_paths.append(clip_dest)

    # Concatenate
    silent_video = temp_dir / "silent.mp4"
    logger.info("[ffmpeg] Concatenating clips …")
    _concat_clips(clip_paths, silent_video)

    # Add audio
    final_path = out_dir / "rendered.mp4"
    logger.info("[ffmpeg] Adding master audio …")
    _add_audio(silent_video, audio_path, final_path)

    # Cleanup
    if not keep_temp:
        logger.debug("[ffmpeg] Cleaning up temp files …")
        for p in clip_paths:
            p.unlink(missing_ok=True)
        silent_video.unlink(missing_ok=True)
        concat_list = temp_dir / "concat_list.txt"
        concat_list.unlink(missing_ok=True)
        try:
            temp_dir.rmdir()
        except OSError:
            pass  # not empty — kept intentionally

    logger.success(f"[ffmpeg] Rendered: {final_path}")
    return final_path
