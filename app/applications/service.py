"""Phase 7 application command-service wiring."""

from app.applications.windows import WindowsApplicationExecutor
from app.commands.router import CommandService
from app.commands.schema import IntentName


def create_application_command_service() -> CommandService:
    """Build the existing policy pipeline with only the approved Edge executor."""
    return CommandService(executors={IntentName.OPEN_APPLICATION: WindowsApplicationExecutor()})
