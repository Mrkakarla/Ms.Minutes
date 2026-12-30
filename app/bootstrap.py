"""Application bootstrap primitives for the Phase 1 skeleton."""

from pathlib import Path

from app.core.config import AppConfig, load_config


def load_application_config(path: Path | None = None) -> AppConfig:
    """Load the example or user configuration without starting services."""
    config_path = path or Path("config.toml")
    return load_config(config_path)
