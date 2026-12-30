# Architecture

## Phase 2 UI

Siri uses PySide6 6.11.2 for the desktop UI. PySide6 is free and open source under the LGPL, has native Windows support, and provides the Qt event loop, signals, timers, and painting APIs needed for a responsive desktop shell without introducing a separate rendering runtime.

The orb is a custom `QWidget` painted with `QPainter`. A bounded `QTimer` drives state-specific motion, and the timer stops when reduced motion is enabled or the widget is hidden/minimized. Idle and active frame limits are selected from configuration. The gallery is a separate script and is clearly labelled; it is not reachable from normal application startup.

The UI thread owns only visual state. Audio, speech, commands, persistence, and Ollama services are not present yet and must connect later through signals/event boundaries rather than blocking the Qt thread.

## Phase 6 command boundary

The command service accepts untrusted transcript text, produces a typed intent through a deterministic parser, validates it through an independent policy validator, returns a confirmation requirement when needed, and only then looks up an executor. Executors and verifiers are protocols; Phase 6 installs no concrete action executor. This makes later applications, timers, system controls, files, and local AI proposals pass through the same policy boundary.

Phase 7 adds only `WindowsApplicationExecutor` for the approved Edge target. It discovers a resolved executable under standard Windows Edge roots and launches one fixed path with `shell=False` and no user-controlled arguments. Missing, unapproved, malformed, or augmented targets return structured blocked or failed results before any process launch.

## Phase 8 timers

`TimerExecutor` receives only policy-approved timer intents and delegates to the persisted `TimerManager`. The manager owns timer threads and typed lifecycle records, exposes cancellation, pause/resume, remaining-time, and fire callbacks, and returns structured IDs/status/data through the command result. `TimerStore` persists lifecycle state in SQLite and restores active timers without blocking the UI.

Completion events cross a Qt signal bridge before invoking local SAPI voice and Windows desktop notification adapters. Timer threads never touch UI objects directly. Multiple timers require explicit IDs for control operations; ambiguous no-ID requests fail closed.

## Phase 9 system controls

System-control intents use the same `CommandService → PolicyValidator → WindowsSystemControlExecutor` path. Confirmation-required operations create one-use sealed grants bound to the exact pending intent with a 30-second expiry; a bare affirmative cannot authorize execution. DOUBLE policy actions require two distinct tokens. The UI presents buttons bound to the exact grant. Volume/mute use Core Audio readback. Lock/sleep/power operations use fixed Win32 APIs and report request acceptance, not completed state. Restart/shutdown use a 60-second grace and native shutdown privilege adjustment. Settings and Task Manager use fixed targets. Read-only Wi-Fi connection state uses `WlanEnumInterfaces`; this driver returns zero physical-radio records from `WlanQueryInterface`, so radio state/toggle is blocked. Bluetooth status has an optional read-only `Windows.Devices.Radios.Radio.GetRadiosAsync` adapter and verifies each enumerated Bluetooth radio's state; unknown state, denied enumeration, missing hardware, and API errors fail closed. The selected Python 3.14 environment has no `winrt`/`winsdk` projection, so the production Bluetooth command currently remains unavailable. `RequestAccessAsync` is not called: Microsoft documents that enumeration and state reads need no permission, while access requests are for controlling radios and may prompt. Bluetooth mutations remain unavailable. No shell fallback is permitted.

## Phase 5 TTS

Text-to-speech uses a replaceable `TTSBackend` interface. The current backend is Windows SAPI through `pywin32==312`; it uses installed system voices and downloads no voice model. `SpeechEngine` owns one worker thread, replaces pending requests, interrupts current playback on a newer request or stop, ignores empty text, and emits started, finished, or failed events. The UI receives those events through Qt signals, so `SPEAKING` reflects SAPI playback callbacks rather than an assumed state.
