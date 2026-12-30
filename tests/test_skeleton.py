import unittest
from pathlib import Path


class SkeletonTests(unittest.TestCase):
    def test_required_phase_one_paths_exist(self) -> None:
        root = Path(__file__).parents[1]
        required = [
            "app/main.py", "app/bootstrap.py", "app/core/config.py",
            "app/core/logging_setup.py", "config.example.toml", "requirements.txt",
            "pyproject.toml", "README.md", "LICENSE", ".gitignore",
            "PROGRESS.md", "DECISIONS.md", "SPEC_COVERAGE.md",
        ]
        for relative_path in required:
            with self.subTest(relative_path=relative_path):
                self.assertTrue((root / relative_path).is_file())

    def test_phase_one_foundation_has_no_device_or_network_modules(self) -> None:
        root = Path(__file__).parents[1] / "app"
        source = "\n".join(path.read_text(encoding="utf-8") for path in root.rglob("*.py"))
        self.assertNotIn("QAudioSource", source)
        self.assertNotIn("requests", source)
        self.assertNotIn("httpx", source)


if __name__ == "__main__":
    unittest.main()
