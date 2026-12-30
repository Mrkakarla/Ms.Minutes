"""Phase 8 command-service wiring for approved application and timer intents."""

from app.applications.windows import WindowsApplicationExecutor
from app.commands.router import CommandService
from app.commands.schema import IntentName
from app.timers.executor import TimerExecutor
from app.timers.manager import TimerManager
from app.timers.store import TimerStore
from app.system_controls.windows import WindowsSystemControlExecutor


def create_command_service(timer_manager: TimerManager | None = None, store: TimerStore | None = None, on_fire=None) -> tuple[CommandService, TimerManager]:
    manager = timer_manager or TimerManager(on_fire=on_fire, store=store)
    system_executor = WindowsSystemControlExecutor()
    service = CommandService(executors={
        IntentName.OPEN_APPLICATION: WindowsApplicationExecutor(),
        **{intent_name: TimerExecutor(manager) for intent_name in (
            IntentName.SET_TIMER,
            IntentName.CANCEL_TIMER,
            IntentName.SHOW_TIMERS,
            IntentName.TIMER_REMAINING,
            IntentName.PAUSE_TIMER,
            IntentName.RESUME_TIMER,
        )},
        **{intent_name: system_executor for intent_name in (
            IntentName.VOLUME_UP, IntentName.VOLUME_DOWN, IntentName.SET_VOLUME,
            IntentName.MUTE, IntentName.UNMUTE, IntentName.LOCK_COMPUTER,
            IntentName.SLEEP_COMPUTER, IntentName.RESTART_COMPUTER,
            IntentName.SHUTDOWN_COMPUTER, IntentName.CANCEL_SHUTDOWN,
            IntentName.OPEN_SETTINGS, IntentName.OPEN_TASK_MANAGER,
            IntentName.BLUETOOTH_STATUS, IntentName.BLUETOOTH_SETTINGS,
            IntentName.BLUETOOTH_ENABLE, IntentName.BLUETOOTH_DISABLE,
            IntentName.WIFI_STATUS, IntentName.WIFI_SETTINGS,
            IntentName.WIFI_ENABLE, IntentName.WIFI_DISABLE,
        )},
    })
    return service, manager
