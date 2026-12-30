"""Structured, redacted, size-limited application logging."""

from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import re
from typing import Any

_SECRET_KEY = re.compile(r"(password|passwd|token|api[_-]?key|secret|card[_-]?number|private[_-]?key)", re.IGNORECASE)
_SECRET_VALUE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|Bearer\s+[A-Za-z0-9._-]+|\d{13,19})\b", re.IGNORECASE)
_REDACTED = "[REDACTED]"


def redact(value: Any) -> Any:
    """Recursively redact secret-like keys and values before logging."""
    if isinstance(value, dict):
        return {
            _REDACTED if _SECRET_KEY.search(str(key)) else str(key): _REDACTED
            if _SECRET_KEY.search(str(key))
            else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return _SECRET_VALUE.sub(_REDACTED, value)
    return value


class JsonFormatter(logging.Formatter):
    """Render minimal structured records as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        if hasattr(record, "metadata"):
            payload["metadata"] = redact(record.metadata)
        return json.dumps(payload, sort_keys=True)


def configure_logging(log_dir: Path, max_bytes: int = 1_048_576, backup_count: int = 3) -> logging.Logger:
    """Configure the three Phase 1 log files and return the application logger."""
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("siri")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    formatter = JsonFormatter()
    for filename, level in (("application.log", logging.DEBUG), ("security.log", logging.INFO), ("error.log", logging.ERROR)):
        handler = RotatingFileHandler(log_dir / filename, encoding="utf-8", maxBytes=max_bytes, backupCount=backup_count)
        handler.setLevel(level)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


def log_event(logger: logging.Logger, level: int, message: str, metadata: dict[str, Any] | None = None) -> None:
    """Write a minimal event with metadata passed through redaction."""
    logger.log(level, message, extra={"metadata": redact(metadata or {})})


def close_logging(logger: logging.Logger) -> None:
    """Close and detach file handlers, primarily for clean shutdown and tests."""
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
