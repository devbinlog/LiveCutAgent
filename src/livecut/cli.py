"""CLI entry point for LiveCut Agent.

Usage:
    livecut run --cams cam01.mp4 cam02.mp4 --audio audio.wav --out data/runs/run1
    livecut eval --cams cam01.mp4 cam02.mp4 --audio audio.wav --out data/evals/eval1
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from loguru import logger

from livecut.config import settings


def _configure_logging(out_dir: Path, level: str = settings.log_level) -> None:
    log_path = out_dir / "livecut.log"
    out_dir.mkdir(parents=True, exist_ok=True)
    logger.remove()
    logger.add(sys.stderr, level=level, colorize=True, format="<green>{time:HH:mm:ss}</green> | <level>{level}</level> | {message}")
    logger.add(log_path, level="DEBUG", rotation="10 MB", encoding="utf-8")
    logger.debug(f"Log file: {log_path}")


def cmd_run(args: argparse.Namespace) -> int:
    """End-to-end pipeline: analyse → decide → render."""
    out_dir = Path(args.out)
    _configure_logging(out_dir, args.log_level)

    cam_paths = [Path(p) for p in args.cams]
    audio_path = Path(args.audio)

    for p in cam_paths + [audio_path]:
        if not p.exists():
            logger.error(f"File not found: {p}")
            return 1

    logger.info(f"LiveCut run | cams={[str(p) for p in cam_paths]} audio={audio_path} out={out_dir}")

    from livecut.pipeline import run_pipeline

    try:
        run_pipeline(
            cam_paths=cam_paths,
            audio_path=audio_path,
            out_dir=out_dir,
            min_shot_sec=args.min_shot,
            max_shot_sec=args.max_shot,
            analysis_fps=args.fps,
            high_energy_threshold=args.high_energy_threshold,
            keep_temp=args.keep_temp,
        )
    except Exception as exc:
        logger.exception(f"Pipeline failed: {exc}")
        return 1

    logger.success(f"Done. Output: {out_dir}")
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    """Run baseline comparison and print metrics table."""
    out_dir = Path(args.out)
    _configure_logging(out_dir, args.log_level)

    from livecut.eval.compare import run_comparison

    cam_paths = [Path(p) for p in args.cams]
    audio_path = Path(args.audio)

    try:
        run_comparison(cam_paths=cam_paths, audio_path=audio_path, out_dir=out_dir)
    except Exception as exc:
        logger.exception(f"Eval failed: {exc}")
        return 1

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="livecut",
        description="LiveCut Agent — multicam band-performance automatic cut editing",
    )
    parser.add_argument("--log-level", default=settings.log_level, choices=["DEBUG", "INFO", "WARNING", "ERROR"])

    sub = parser.add_subparsers(dest="command", required=True)

    # ── run ────────────────────────────────────────────────────────────────
    run_p = sub.add_parser("run", help="Run the full pipeline")
    run_p.add_argument("--cams", nargs="+", required=True, metavar="CAM", help="Camera video files")
    run_p.add_argument("--audio", required=True, metavar="AUDIO", help="Master audio WAV file")
    run_p.add_argument("--out", required=True, metavar="DIR", help="Output directory")
    run_p.add_argument("--min-shot", type=float, default=settings.min_shot_sec)
    run_p.add_argument("--max-shot", type=float, default=settings.max_shot_sec)
    run_p.add_argument("--fps", type=float, default=settings.analysis_fps)
    run_p.add_argument("--high-energy-threshold", type=float, default=settings.high_energy_threshold)
    run_p.add_argument("--keep-temp", action="store_true", default=settings.keep_temp_files)
    run_p.set_defaults(func=cmd_run)

    # ── eval ───────────────────────────────────────────────────────────────
    eval_p = sub.add_parser("eval", help="Compare baselines against LiveCut")
    eval_p.add_argument("--cams", nargs="+", required=True, metavar="CAM")
    eval_p.add_argument("--audio", required=True, metavar="AUDIO")
    eval_p.add_argument("--out", required=True, metavar="DIR")
    eval_p.set_defaults(func=cmd_eval)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
