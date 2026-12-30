import json
import logging
import tempfile
import unittest
from pathlib import Path

from app.core.logging_setup import close_logging, configure_logging, log_event, redact


class LoggingTests(unittest.TestCase):
    def test_redact_removes_secret_keys_and_values(self) -> None:
        value = {"password": "not-for-logs", "message": "Bearer abcdefghijk", "nested": ["4111111111111111"]}
        redacted = redact(value)
        self.assertNotIn("not-for-logs", str(redacted))
        self.assertNotIn("abcdefghijk", str(redacted))
        self.assertNotIn("4111111111111111", str(redacted))
        self.assertIn("REDACTED", str(redacted))

    def test_configure_logging_creates_three_redacted_logs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            logger = configure_logging(Path(directory), max_bytes=2048, backup_count=1)
            log_event(logger, logging.INFO, "command completed", {"token": "secret-token", "command": "set timer"})
            log_event(logger, logging.WARNING, "security check", {"password": "secret-password"})
            log_event(logger, logging.ERROR, "failure", {"card_number": "4111111111111111"})
            for handler in logger.handlers:
                handler.flush()
            log_dir = Path(directory)
            self.assertTrue((log_dir / "application.log").is_file())
            self.assertTrue((log_dir / "security.log").is_file())
            self.assertTrue((log_dir / "error.log").is_file())
            application = (log_dir / "application.log").read_text(encoding="utf-8")
            self.assertNotIn("secret-token", application)
            self.assertNotIn("secret-password", application)
            self.assertNotIn("4111111111111111", application)
            for line in application.splitlines():
                json.loads(line)
            close_logging(logger)


if __name__ == "__main__":
    unittest.main()
