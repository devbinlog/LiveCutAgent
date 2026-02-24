"""Central configuration via pydantic-settings (reads from .env)."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Logging
    log_level: str = Field("INFO", description="Logging verbosity")
    log_dir: Path = Field(Path("data/logs"), description="Directory for log files")

    # Audio
    audio_sr: int = Field(22050, description="Librosa sample rate")

    # Vision
    analysis_fps: float = Field(10.0, description="Frames per second for vision sampling")

    # Decision
    min_shot_sec: float = Field(1.2, description="Minimum shot duration in seconds")
    max_shot_sec: float = Field(4.0, description="Maximum shot duration in seconds")
    high_energy_threshold: float = Field(0.65, description="Energy level above which cuts increase")
    low_energy_threshold: float = Field(0.35, description="Energy level below which long-takes apply")

    # FFmpeg
    ffmpeg_bin: str = Field("ffmpeg", description="Path or name of ffmpeg binary")
    ffprobe_bin: str = Field("ffprobe", description="Path or name of ffprobe binary")
    ffmpeg_preset: str = Field("medium", description="FFmpeg encoding preset")
    ffmpeg_crf: int = Field(23, description="FFmpeg CRF quality (lower = better)")

    # Dev
    keep_temp_files: bool = Field(False, description="Keep intermediate temp files")


# Module-level singleton — re-instantiated per process
settings = Settings()
