from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration. Override with env vars, e.g. ST_DATA_DIR=/tmp/jobs."""

    model_config = SettingsConfigDict(env_prefix="ST_")

    data_dir: Path = Path("data/jobs")
    max_upload_mb: int = 100
    max_duration_s: float = 240.0  # 4 min: keeps peak memory within a 8 GB machine
    device: str = "auto"  # "auto" | "cpu" | "cuda"
    cors_origins: list[str] = ["http://localhost:5173"]
