import tempfile
import unittest
import os
from pathlib import Path
from unittest.mock import Mock

from app.applications.windows import WindowsApplicationDiscovery, WindowsApplicationExecutor
from app.applications.service import create_application_command_service
from app.commands.router import CommandService
from app.commands.schema import ExecutionStatus, Intent, IntentName


class ApplicationsTests(unittest.TestCase):
    def test_discovery_accepts_only_validated_edge_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            executable = root / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b"test")
            discovery = WindowsApplicationDiscovery([root])
            target = discovery.discover("edge")
            self.assertIsNotNone(target)
            self.assertEqual(target.executable, executable.resolve())
            self.assertIsNone(discovery.discover("notepad"))

    def test_executor_uses_one_fixed_argument_and_no_shell(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            executable = root / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b"test")
            process = Mock(pid=1234)
            popen = Mock(return_value=process)
            executor = WindowsApplicationExecutor(WindowsApplicationDiscovery([root]), popen)
            result = executor.execute(Intent(IntentName.OPEN_APPLICATION, {"application": "edge"}))
            self.assertEqual(result.status, ExecutionStatus.COMPLETED)
            expected_flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
            popen.assert_called_once_with([str(executable.resolve())], shell=False, close_fds=True, creationflags=expected_flags)

    def test_extra_parameters_are_blocked(self) -> None:
        popen = Mock()
        executor = WindowsApplicationExecutor(WindowsApplicationDiscovery([]), popen)
        result = executor.execute(Intent(IntentName.OPEN_APPLICATION, {"application": "edge", "arguments": "--unsafe"}))
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        popen.assert_not_called()

    def test_router_policy_still_precedes_application_executor(self) -> None:
        popen = Mock()
        executor = WindowsApplicationExecutor(WindowsApplicationDiscovery([]), popen)
        result = CommandService(executors={IntentName.OPEN_APPLICATION: executor}).handle("open unknown app")
        self.assertEqual(result.execution.status, ExecutionStatus.NOT_RUN)
        popen.assert_not_called()

    def test_application_service_factory_uses_existing_typed_router(self) -> None:
        service = create_application_command_service()
        result = service.handle("open unknown app")
        self.assertEqual(result.execution.status, ExecutionStatus.NOT_RUN)

    def test_application_source_has_no_shell_or_user_command_construction(self) -> None:
        source = Path("app/applications/windows.py").read_text(encoding="utf-8")
        self.assertNotIn("shell=True", source)
        self.assertNotIn("cmd.exe", source.lower())
        self.assertNotIn("powershell", source.lower())
        self.assertNotIn("os.system", source)


if __name__ == "__main__":
    unittest.main()
