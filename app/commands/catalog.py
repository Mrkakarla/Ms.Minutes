"""Explicit Phase 6 command catalog; later phases may add approved entries."""

from types import MappingProxyType

from app.commands.schema import CommandSpec, ConfirmationKind, IntentName, RiskLevel


CATALOG = MappingProxyType({
    IntentName.OPEN_APPLICATION: CommandSpec(IntentName.OPEN_APPLICATION, RiskLevel.LOW, ConfirmationKind.NONE, "Open the explicitly approved application target"),
    IntentName.SET_TIMER: CommandSpec(IntentName.SET_TIMER, RiskLevel.LOW, ConfirmationKind.NONE, "Create a timer for a validated duration"),
    IntentName.CANCEL_TIMER: CommandSpec(IntentName.CANCEL_TIMER, RiskLevel.LOW, ConfirmationKind.NONE, "Cancel a selected timer"),
    IntentName.SHOW_TIMERS: CommandSpec(IntentName.SHOW_TIMERS, RiskLevel.SAFE, ConfirmationKind.NONE, "Show active timers"),
    IntentName.TIMER_REMAINING: CommandSpec(IntentName.TIMER_REMAINING, RiskLevel.SAFE, ConfirmationKind.NONE, "Report remaining timer time"),
    IntentName.PAUSE_TIMER: CommandSpec(IntentName.PAUSE_TIMER, RiskLevel.LOW, ConfirmationKind.NONE, "Pause a selected timer"),
    IntentName.RESUME_TIMER: CommandSpec(IntentName.RESUME_TIMER, RiskLevel.LOW, ConfirmationKind.NONE, "Resume a selected timer"),
    IntentName.VOLUME_UP: CommandSpec(IntentName.VOLUME_UP, RiskLevel.LOW, ConfirmationKind.NONE, "Increase system volume"),
    IntentName.VOLUME_DOWN: CommandSpec(IntentName.VOLUME_DOWN, RiskLevel.LOW, ConfirmationKind.NONE, "Decrease system volume"),
    IntentName.SET_VOLUME: CommandSpec(IntentName.SET_VOLUME, RiskLevel.LOW, ConfirmationKind.NONE, "Set system volume percentage"),
    IntentName.MUTE: CommandSpec(IntentName.MUTE, RiskLevel.LOW, ConfirmationKind.NONE, "Mute system audio"),
    IntentName.UNMUTE: CommandSpec(IntentName.UNMUTE, RiskLevel.LOW, ConfirmationKind.NONE, "Unmute system audio"),
    IntentName.LOCK_COMPUTER: CommandSpec(IntentName.LOCK_COMPUTER, RiskLevel.MEDIUM, ConfirmationKind.SINGLE, "Lock the computer"),
    IntentName.SLEEP_COMPUTER: CommandSpec(IntentName.SLEEP_COMPUTER, RiskLevel.MEDIUM, ConfirmationKind.SINGLE, "Put the computer to sleep"),
    IntentName.RESTART_COMPUTER: CommandSpec(IntentName.RESTART_COMPUTER, RiskLevel.HIGH, ConfirmationKind.SINGLE, "Restart the computer"),
    IntentName.SHUTDOWN_COMPUTER: CommandSpec(IntentName.SHUTDOWN_COMPUTER, RiskLevel.HIGH, ConfirmationKind.SINGLE, "Shut down the computer"),
    IntentName.CANCEL_SHUTDOWN: CommandSpec(IntentName.CANCEL_SHUTDOWN, RiskLevel.LOW, ConfirmationKind.NONE, "Cancel a pending shutdown"),
    IntentName.OPEN_SETTINGS: CommandSpec(IntentName.OPEN_SETTINGS, RiskLevel.SAFE, ConfirmationKind.NONE, "Open Windows Settings"),
    IntentName.OPEN_TASK_MANAGER: CommandSpec(IntentName.OPEN_TASK_MANAGER, RiskLevel.LOW, ConfirmationKind.NONE, "Open Task Manager"),
    IntentName.BLUETOOTH_STATUS: CommandSpec(IntentName.BLUETOOTH_STATUS, RiskLevel.SAFE, ConfirmationKind.NONE, "Report Bluetooth status"),
    IntentName.BLUETOOTH_SETTINGS: CommandSpec(IntentName.BLUETOOTH_SETTINGS, RiskLevel.SAFE, ConfirmationKind.NONE, "Open Bluetooth settings"),
    IntentName.BLUETOOTH_ENABLE: CommandSpec(IntentName.BLUETOOTH_ENABLE, RiskLevel.MEDIUM, ConfirmationKind.SINGLE, "Enable Bluetooth"),
    IntentName.BLUETOOTH_DISABLE: CommandSpec(IntentName.BLUETOOTH_DISABLE, RiskLevel.MEDIUM, ConfirmationKind.SINGLE, "Disable Bluetooth"),
    IntentName.WIFI_STATUS: CommandSpec(IntentName.WIFI_STATUS, RiskLevel.SAFE, ConfirmationKind.NONE, "Report Wi-Fi status"),
    IntentName.WIFI_SETTINGS: CommandSpec(IntentName.WIFI_SETTINGS, RiskLevel.SAFE, ConfirmationKind.NONE, "Open Wi-Fi settings"),
    IntentName.WIFI_ENABLE: CommandSpec(IntentName.WIFI_ENABLE, RiskLevel.MEDIUM, ConfirmationKind.SINGLE, "Enable Wi-Fi"),
    IntentName.WIFI_DISABLE: CommandSpec(IntentName.WIFI_DISABLE, RiskLevel.MEDIUM, ConfirmationKind.SINGLE, "Disable Wi-Fi"),
    IntentName.CONFIRM_ACTION: CommandSpec(IntentName.CONFIRM_ACTION, RiskLevel.SAFE, ConfirmationKind.NONE, "Confirm one displayed pending action"),
    IntentName.CANCEL_PENDING_ACTION: CommandSpec(IntentName.CANCEL_PENDING_ACTION, RiskLevel.SAFE, ConfirmationKind.NONE, "Cancel one displayed pending action"),
    IntentName.DELETE_PERMANENT: CommandSpec(IntentName.DELETE_PERMANENT, RiskLevel.CRITICAL, ConfirmationKind.DOUBLE, "Permanently delete a validated target only after double confirmation"),
    IntentName.EMERGENCY_STOP: CommandSpec(IntentName.EMERGENCY_STOP, RiskLevel.CRITICAL, ConfirmationKind.NONE, "Stop active Siri work through the independent emergency path"),
})

APPROVED_APPLICATIONS = frozenset({"edge"})


def command_spec(name: IntentName) -> CommandSpec:
    return CATALOG[name]
