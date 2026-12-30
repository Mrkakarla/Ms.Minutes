import tempfile
import unittest
from pathlib import Path

from app.core.config import ConfigError, load_config, parse_config


class ConfigTests(unittest.TestCase):
    def test_example_config_loads_with_expected_defaults(self) -> None:
        config = load_config(Path(__file__).parents[1] / "config.example.toml")
        self.assertEqual(config.assistant.name, "Siri")
        self.assertEqual(config.assistant.wake_phrase, "Hey Siri")
        self.assertEqual(config.tts.backend, "sapi")
        self.assertEqual(config.tts.voice_name, "Microsoft Zira Desktop")
        self.assertEqual(config.ai.ollama.primary_model, "nova-qwen:latest")
        self.assertFalse(config.ai.cloud_enabled)
        self.assertEqual(config.ui.idle_fps, 30)

    def test_non_loopback_host_is_rejected(self) -> None:
        with self.assertRaisesRegex(ConfigError, "loopback"):
            parse_config({"ai": {"ollama": {"host": "http://192.168.1.20:11434"}}})

    def test_unknown_key_is_rejected(self) -> None:
        with self.assertRaisesRegex(ConfigError, "Unknown configuration key"):
            parse_config({"assistant": {"unexpected": True}})

    def test_invalid_type_is_rejected(self) -> None:
        with self.assertRaisesRegex(ConfigError, "max_tokens must be an integer"):
            parse_config({"ai": {"ollama": {"max_tokens": "160"}}})

    def test_missing_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigError, "not found"):
                load_config(Path(directory) / "missing.toml")


if __name__ == "__main__":
    unittest.main()
