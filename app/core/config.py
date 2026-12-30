"""Validated TOML configuration for Siri.

Phase 1 deliberately contains no network or service startup code.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
import tomllib


class ConfigError(ValueError):
    """Raised when the configuration is missing or invalid."""


@dataclass(frozen=True)
class AssistantConfig:
    name: str = "Siri"
    wake_phrase: str = "Hey Siri"


@dataclass(frozen=True)
class OllamaConfig:
    host: str = "http://127.0.0.1:11434"
    primary_model: str = "nova-qwen:latest"
    fallback_model: str = "qwen3:1.7b"
    think: bool = False
    max_tokens: int = 160
    temperature_chat: float = 0.5
    temperature_intent: float = 0.1
    context_window: int = 4096
    history_turns: int = 6
    keep_alive: str = "15m"
    preload_model: bool = False
    request_timeout_s: int = 20
    auto_start_ollama: bool = False
    pinned_digests: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class AIConfig:
    provider: str = "ollama"
    enabled: bool = True
    cloud_enabled: bool = False
    ollama: OllamaConfig = field(default_factory=OllamaConfig)


@dataclass(frozen=True)
class UIConfig:
    theme: str = "dark"
    reduced_motion: bool = False
    max_fps: int = 60
    idle_fps: int = 30


@dataclass(frozen=True)
class TTSConfig:
    backend: str = "sapi"
    voice_name: str = "Microsoft Zira Desktop"
    rate: int = 0
    volume: int = 100


@dataclass(frozen=True)
class AppConfig:
    assistant: AssistantConfig = field(default_factory=AssistantConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)


def load_config(path: Path) -> AppConfig:
    """Load and validate a TOML configuration file."""
    if not path.is_file():
        raise ConfigError(f"Configuration file not found: {path}")
    try:
        with path.open("rb") as config_file:
            raw = tomllib.load(config_file)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Invalid TOML in {path}: {exc}") from exc
    return parse_config(raw)


def parse_config(raw: dict[str, Any]) -> AppConfig:
    """Validate a parsed TOML mapping and return immutable settings."""
    _require_mapping(raw, "root")
    _check_keys(raw, {"assistant", "ai", "ui", "tts"}, "root")

    assistant_data = _section(raw, "assistant")
    _check_keys(assistant_data, {"name", "wake_phrase"}, "assistant")
    assistant = AssistantConfig(
        name=_string(assistant_data, "name", "assistant", "Siri"),
        wake_phrase=_string(assistant_data, "wake_phrase", "assistant", "Hey Siri"),
    )
    if not assistant.name.strip():
        raise ConfigError("assistant.name must not be empty")
    if not assistant.wake_phrase.strip():
        raise ConfigError("assistant.wake_phrase must not be empty")

    ai_data = _section(raw, "ai")
    _check_keys(ai_data, {"provider", "enabled", "cloud_enabled", "ollama"}, "ai")
    provider = _string(ai_data, "provider", "ai", "ollama")
    if provider != "ollama":
        raise ConfigError("ai.provider must be 'ollama' in this release")
    enabled = _bool(ai_data, "enabled", "ai", True)
    cloud_enabled = _bool(ai_data, "cloud_enabled", "ai", False)
    if cloud_enabled:
        raise ConfigError("ai.cloud_enabled must remain false; cloud providers are out of scope")

    ollama_data = _section(ai_data, "ollama")
    ollama_keys = {
        "host", "primary_model", "fallback_model", "think", "max_tokens",
        "temperature_chat", "temperature_intent", "context_window", "history_turns",
        "keep_alive", "preload_model", "request_timeout_s", "auto_start_ollama",
        "pinned_digests",
    }
    _check_keys(ollama_data, ollama_keys, "ai.ollama")
    ollama = OllamaConfig(
        host=_string(ollama_data, "host", "ai.ollama", OllamaConfig.host),
        primary_model=_string(ollama_data, "primary_model", "ai.ollama", OllamaConfig.primary_model),
        fallback_model=_string(ollama_data, "fallback_model", "ai.ollama", OllamaConfig.fallback_model),
        think=_bool(ollama_data, "think", "ai.ollama", OllamaConfig.think),
        max_tokens=_int(ollama_data, "max_tokens", "ai.ollama", OllamaConfig.max_tokens),
        temperature_chat=_float(ollama_data, "temperature_chat", "ai.ollama", OllamaConfig.temperature_chat),
        temperature_intent=_float(ollama_data, "temperature_intent", "ai.ollama", OllamaConfig.temperature_intent),
        context_window=_int(ollama_data, "context_window", "ai.ollama", OllamaConfig.context_window),
        history_turns=_int(ollama_data, "history_turns", "ai.ollama", OllamaConfig.history_turns),
        keep_alive=_string(ollama_data, "keep_alive", "ai.ollama", OllamaConfig.keep_alive),
        preload_model=_bool(ollama_data, "preload_model", "ai.ollama", OllamaConfig.preload_model),
        request_timeout_s=_int(ollama_data, "request_timeout_s", "ai.ollama", OllamaConfig.request_timeout_s),
        auto_start_ollama=_bool(ollama_data, "auto_start_ollama", "ai.ollama", OllamaConfig.auto_start_ollama),
        pinned_digests=_digests(ollama_data.get("pinned_digests", {})),
    )
    _validate_ollama(ollama)
    ai = AIConfig(provider=provider, enabled=enabled, cloud_enabled=cloud_enabled, ollama=ollama)

    ui_data = _section(raw, "ui")
    _check_keys(ui_data, {"theme", "reduced_motion", "max_fps", "idle_fps"}, "ui")
    ui = UIConfig(
        theme=_string(ui_data, "theme", "ui", UIConfig.theme),
        reduced_motion=_bool(ui_data, "reduced_motion", "ui", UIConfig.reduced_motion),
        max_fps=_int(ui_data, "max_fps", "ui", UIConfig.max_fps),
        idle_fps=_int(ui_data, "idle_fps", "ui", UIConfig.idle_fps),
    )
    if ui.theme not in {"dark", "light"}:
        raise ConfigError("ui.theme must be 'dark' or 'light'")
    if not 1 <= ui.idle_fps <= ui.max_fps <= 240:
        raise ConfigError("ui FPS values must satisfy 1 <= idle_fps <= max_fps <= 240")

    tts_data = _section(raw, "tts")
    _check_keys(tts_data, {"backend", "voice_name", "rate", "volume"}, "tts")
    tts = TTSConfig(
        backend=_string(tts_data, "backend", "tts", TTSConfig.backend),
        voice_name=_string(tts_data, "voice_name", "tts", TTSConfig.voice_name),
        rate=_int(tts_data, "rate", "tts", TTSConfig.rate),
        volume=_int(tts_data, "volume", "tts", TTSConfig.volume),
    )
    if tts.backend != "sapi":
        raise ConfigError("tts.backend must be 'sapi' in this release")
    if not -10 <= tts.rate <= 10 or not 0 <= tts.volume <= 100:
        raise ConfigError("tts.rate must be -10..10 and tts.volume must be 0..100")
    if not tts.voice_name.strip():
        raise ConfigError("tts.voice_name must not be empty")
    return AppConfig(assistant=assistant, ai=ai, ui=ui, tts=tts)


def _validate_ollama(config: OllamaConfig) -> None:
    parsed = urlsplit(config.host)
    if parsed.scheme != "http" or parsed.username or parsed.password or parsed.path not in {"", "/"}:
        raise ConfigError("ai.ollama.host must be an http loopback URL")
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ConfigError("ai.ollama.host must use a loopback host")
    if not 1 <= config.max_tokens <= 8192:
        raise ConfigError("ai.ollama.max_tokens must be between 1 and 8192")
    if not 0 <= config.temperature_chat <= 2 or not 0 <= config.temperature_intent <= 2:
        raise ConfigError("ai.ollama temperatures must be between 0 and 2")
    if config.context_window < 256 or config.history_turns < 0 or config.request_timeout_s < 1:
        raise ConfigError("ai.ollama context, history, and timeout values are out of range")


def _section(mapping: dict[str, Any], key: str) -> dict[str, Any]:
    value = mapping.get(key, {})
    _require_mapping(value, key)
    return value


def _require_mapping(value: Any, label: str) -> None:
    if not isinstance(value, dict):
        raise ConfigError(f"{label} must be a TOML table")


def _check_keys(mapping: dict[str, Any], allowed: set[str], label: str) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise ConfigError(f"Unknown configuration key(s) in {label}: {', '.join(unknown)}")


def _value(mapping: dict[str, Any], key: str, label: str, default: Any) -> Any:
    return mapping[key] if key in mapping else default


def _string(mapping: dict[str, Any], key: str, label: str, default: str) -> str:
    value = _value(mapping, key, label, default)
    if not isinstance(value, str):
        raise ConfigError(f"{label}.{key} must be a string")
    return value


def _bool(mapping: dict[str, Any], key: str, label: str, default: bool) -> bool:
    value = _value(mapping, key, label, default)
    if not isinstance(value, bool):
        raise ConfigError(f"{label}.{key} must be true or false")
    return value


def _int(mapping: dict[str, Any], key: str, label: str, default: int) -> int:
    value = _value(mapping, key, label, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{label}.{key} must be an integer")
    return value


def _float(mapping: dict[str, Any], key: str, label: str, default: float) -> float:
    value = _value(mapping, key, label, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{label}.{key} must be a number")
    return float(value)


def _digests(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise ConfigError("ai.ollama.pinned_digests must be a TOML table")
    if any(not isinstance(key, str) or not isinstance(digest, str) or not digest.strip() for key, digest in value.items()):
        raise ConfigError("ai.ollama.pinned_digests must map model names to non-empty strings")
    return dict(value)
