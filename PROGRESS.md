# Progress

## 2026-10-01 — Phase 1 initial session

### Implemented

- Created the local-only project skeleton under `app/`, `tests/`, `assets/`, `docs/`, and `scripts/`.
- Added standard-library TOML configuration parsing and validation for the Siri and Ollama schema from addendum C.8.
- Added structured JSON logging with separate rotating application, security, and error logs plus redaction.
- Added `config.example.toml`, `.gitignore`, `pyproject.toml`, `requirements.txt`, `README.md`, and MIT `LICENSE`.
- Initialized the three required state files.

### Dependencies

No runtime or test packages were added. Python standard library only.

### Verification

- `py -m compileall -q app` -> `compileall: PASS`.
- `py -m unittest discover -s tests -v` -> 9 tests, `OK`.
- Git was initialized locally with no remote, commit, push, or network operation.
- Physical microphone, speaker, UI, frame rate, and Ollama latency are not Phase 1 claims and were not tested.

### Security decisions

No security non-negotiable was disabled. Configuration rejects non-loopback Ollama hosts, and logging redacts secret-like values.

### Deviations and open work

- The original master specification was not supplied. Unresolved references are listed in `DECISIONS.md`; no missing requirements were invented.
- The Phase 3 wake-word feasibility gate remains open because `openwakeword` is not installed. See `DECISIONS.md`.
- Phase 1 is complete pending user approval. The next step is planning Phase 2 UI; do not begin it in this session.

## 2026-10-01 — Phase 2 UI session

### Implemented

- Added a custom-painted PySide6 orb with IDLE, LISTENING, PROCESSING, SPEAKING, ERROR, and DISABLED states.
- Added state-specific motion, smoothed audio-level input, error presentation, reduced-motion mode, and idle/active FPS limits.
- Added hidden/minimized animation pausing and a compact Siri window with transcript/response placeholders.
- Added a separate, clearly labelled synthetic gallery at `scripts/demo_gallery.py`.

### Dependencies

- Added `PySide6==6.11.2` to `requirements.txt` and project metadata. It was installed and imported successfully on this Windows machine.

### Verification

- `QT_QPA_PLATFORM=offscreen py -m unittest tests.test_ui -v` -> 4 tests, `OK`.
- `QT_QPA_PLATFORM=offscreen py -m unittest discover -s tests -v` -> 13 tests, `OK`.
- An offscreen gallery launch printed `gallery_title: Siri - Demo Gallery`, `gallery_label: DEMO / GALLERY MODE - synthetic audio only`, and `orb_state: IDLE`.
- Offscreen Qt emitted a font-directory warning from the wheel; rendering assertions still passed.
- Real-machine smoothness, FPS, CPU use, visual quality, microphone-driven levels, and installed-app behavior remain unverified.

### Security decisions and deviations

- No security non-negotiable was disabled. No audio, network, model, command, or hardware code was added.
- The unavailable master-spec references remain unresolved; Phase 2 follows only the explicit UI requirements in the approved addendum.
- Phase 2 code-path verification is complete. Real-machine smoothness, FPS, CPU use, visual quality, microphone-driven levels, and installed-app behavior remain unverified.

## 2026-10-01 — Phase 3 Audio / Push-to-talk

### Decision

- The user approved Option 3: push-to-talk using `CTRL+ALT+S` for now.
- `assistant.wake_phrase` remains exactly `Hey Siri` as the intended final phrase.
- Wake-word detection is disabled until a real, verified `Hey Siri` model exists.
- Custom detector training is a future optional task, not a Phase 3 blocker.

### Implemented

- Added modular `AudioInput`, `PushToTalkController`, native Windows low-level hotkey handling, and a disabled wake-detector interface.
- Added `sounddevice==0.5.6` microphone capture with mono 16 kHz, 16-bit defaults.
- Connected PTT state and sanitized audio levels to the orb through Qt signals; no UI widget is touched from audio or hook threads.
- Raw audio is ephemeral and is not persisted or logged.

### Verification

- `py -m unittest tests.test_audio -v` -> 6 tests, `OK`.
- Integrated audio, UI, and config tests -> 15 tests, `OK`.
- `py -m compileall -q app` -> `compileall: PASS`.
- `py -m unittest discover -s tests -v` -> 19 tests, `OK`.
- `sounddevice 0.5.6` enumerated available Windows microphone devices, including the Intel microphone array. No recording stream was opened.
- Physical microphone capture, hotkey behavior, audio device compatibility under capture, and wake-word detection remain unverified on the user's machine.

### Security decisions and deviations

- No Ollama model was modified, downloaded, created, deleted, or replaced.
- Wake detection remains disabled; no alternate phrase is used.
- No security or privacy requirement was weakened.

## Phase 6 gate — 2026-10-01

The user approved proceeding from the authoritative session context. Added only the Phase 6 non-executing foundation: typed intent and result schema, explicit four-entry catalog, deterministic parser, independent policy validator, double-confirmation result for direct permanent deletion, model-proposal denial, protected-target checks, executor/verifier protocols, unavailable executor, and command service pipeline.

### Security and scope

- Unknown, malformed, untrusted, and prompt-injection-like text cannot reach an executor.
- Policy validation runs before executor lookup or invocation.
- No later-phase executors, shell/PowerShell/subprocess paths, filesystem or registry actions, network actions, or LLM routes were added.
- Exact additional catalog entries and confirmation wording from the unavailable master document remain unspecified and were not guessed.

### Verification

- Focused router/security suite: 8 tests, `OK`.

## 2026-10-01 — Phase 7 Applications

### Implemented

- Added strict Windows Edge discovery across approved installation roots.
- Added a typed `WindowsApplicationExecutor` behind the existing command policy pipeline.
- Added production wiring through `create_application_command_service()`.
- Rejected unapproved applications, extra parameters, arbitrary arguments, PATH lookup, shell execution, and missing targets with structured results.

### Verification

- Focused application suite: 6 tests, `OK`.
- Real Windows launch through `CommandService`: intent `OPEN_APPLICATION`, policy `ALLOW`, execution `COMPLETED`, verification `VERIFIED`.
- Full regression, compile, and boundary scans are run below before phase close.

## 2026-10-01 — Phase 1-8 specification reconciliation

Recovered and read the available master DOCX copy (68,568 bytes; the filesystem filename lacks the supplied `(3)` suffix), then reconciled its Phase 1-8 and cross-cutting requirements against implementation and coverage. No code changed. Discrepancies are recorded in `DECISIONS.md`.

Key corrections: Phase 8 is partial because countdown/status commands, pause/resume, notifications, and persistence are missing; Phase 7 is partial because only Edge open is implemented; Phase 3 has missing continuous/VAD/silence/selection behavior; Phase 6 has only the approved foundation subset; and Phase 9 now has an explicit master operation catalog but remains unimplemented by instruction.

### Security decisions and deviations

- Only the explicitly named Edge target was implemented; no broader application catalog was invented.
- No shell, PowerShell, arbitrary subprocess, filesystem, registry, network, LLM, timer, or system-control feature was added.

## 2026-10-01 — Phase 8 Timers

### Implemented

- Added multiple persisted timer records with stable IDs and scheduled, paused, fired, and cancelled lifecycle statuses.
- Added validated duration conversion for seconds, minutes, and hours with a 24-hour maximum, countdown/remaining-time reporting, pause/resume, cancellation, and ambiguity rejection.
- Added `SET_TIMER`, `CANCEL_TIMER`, `SHOW_TIMERS`, `TIMER_REMAINING`, `PAUSE_TIMER`, and `RESUME_TIMER` through the existing command/policy/executor pipeline.
- Added SQLite persistence and restore of active timers.
- Added local completion voice notification through SAPI and Windows desktop notification requests through Qt, both queued off the timer thread.

### Verification

- Focused timer suite: 11 tests, `OK`.
- Real Windows command-service probe: `SET_TIMER`, policy `ALLOW`, execution `COMPLETED`, verification `VERIFIED`, callback fired, final status `FIRED`.
- Integrated physical notification probe: timer `FIRED`, voice completion callback `True`, desktop notification requested, no tray-icon warning. Toast visibility was not independently observable.
- Full regression, compile, and boundary scans are run below before phase close.

### Security decisions and deviations

- Timer input remains subject to the Phase 6 parser and policy validator before scheduling.
- No system controls, filesystem operations, LLM/Ollama routing, plugins, or packaging were added.
- SQLite persistence is implemented for timer state; encryption-at-rest for the application database remains a later persistence/security concern.
- Desktop toast visibility cannot be visually confirmed by the agent in this environment.

## Phase 9 initial gate — resolved

The system-control catalog was recovered from the master specification reconciliation. Phase 9 implementation is recorded below.

## 2026-10-01 — Phase 9 System Controls

### Implemented

- Added typed parser/catalog/policy entries for volume up/down/set, mute/unmute, lock, sleep, restart, shutdown, cancel shutdown, Windows Settings, Task Manager, Bluetooth/Wi-Fi settings, status and radio toggles.
- Added action-bound, 30-second, single-use confirmation IDs and sealed grants; bare affirmative text is not accepted. UI confirmation/cancellation targets only the matching pending action. DOUBLE-policy actions require two distinct confirmations.
- Added native Windows executor paths: Core Audio via pycaw for volume/mute; `LockWorkStation`; `SetSuspendState`; `InitiateSystemShutdownExW` and `AbortSystemShutdownW` with scoped shutdown privilege; fixed Settings URIs and Task Manager target via `ShellExecuteW`.
- Restart/shutdown schedule with a 60-second cancellation grace. Power/lock/sleep/cancel results report `requested` with verification `NOT_RUN` because final state cannot be independently read back.
- Wi-Fi connection state uses native `WlanEnumInterfaces`; radio on/off and toggles fail closed because this adapter reports zero physical-radio state records. Bluetooth state/toggles are unavailable without an approved WinRT radio projection. Settings pages are supported.

### Dependencies

- `pycaw==20260927` and `comtypes==1.4.17` are pinned in project metadata. They were already installed earlier in this work session before the current instruction required approval for new dependency installation; no package was installed during this Phase 9 pass.

### Verification

- Focused system-control and native WLAN adapter suites: 34 tests, `OK`.
- Real Windows volume/mute test recorded original values (100%, unmuted), exercised up/down/set and mute/unmute with Core Audio readback, and restored original values (100%, unmuted).
- Windows accepted fixed-target launches for Settings, Task Manager, Bluetooth Settings, and Wi-Fi Settings; a Task Manager process was observed after launch. Settings foreground visibility was not independently confirmed.
- Physical read-only Wi-Fi status through `CommandService`: `ALLOW`, `COMPLETED`, `VERIFIED`; Realtek 8852BE interface reported `connected`. Native radio-state response had zero physical radios, so enable/disable was not attempted.
- Native WLAN API details were checked read-only: `WlanEnumInterfaces` reports the Realtek 8852BE interface connected; `WlanQueryInterface` returns `dwNumberOfPhys=0`. Only connection state is exposed as verified; radio enabled/disabled state remains unavailable.
- Bluetooth status/toggles remain unavailable because no approved WinRT radio projection is installed. No Bluetooth or Wi-Fi radio state was changed.
- Lock, sleep, restart, shutdown, shutdown cancellation, and radio toggles were not physically invoked. Shutdown/cancel remain implemented but physically unverified; Bluetooth/Wi-Fi radio state/toggles are unavailable.
- Full regression, compile, boundary, router/security, and naming scans are run below before phase close.

### Final Phase 9 validation

- `py -m compileall -q app scripts` -> `PASS`.
- `py -m unittest discover -s tests -v` -> 88 tests, `OK`.
- System-control forbidden-primitives scan -> `clean`.
- Command/security boundary scan -> `clean`.
- Prohibited-name scan -> `clean`.
- Phase 9 remains partial: Bluetooth status/toggles and Wi-Fi radio state/toggles are unavailable on this machine; lock/sleep/power operations are implemented but physically unverified by design.

### Security decisions and deviations

- Lock/sleep use medium-risk single confirmation; restart/shutdown use high-risk single confirmation; radio toggles use medium-risk single confirmation; volume/mute/settings/Task Manager and cancel shutdown use low risk without confirmation.
- Confirmations are action-bound, expire after 30 seconds, and are one-use. No bare affirmative can authorize an operation.
- No shell command, PowerShell, `cmd`, `subprocess`, registry write, or arbitrary executable argument path was added.
- Volume-up/down step is 5 percentage points; the master did not specify a step size.
- Radio controls are not substituted with shell commands; unsupported controls return unavailable.

## Phase 5 initial gate — 2026-10-01 (resolved)

TTS inspection found only the existing UI SPEAKING state; the supplied specification did not select a TTS engine, voice, offline model policy, resource budget, playback behavior, or fallback contract. The user subsequently selected local Windows SAPI, as recorded below.

## 2026-10-01 — Phase 5 Text-to-Speech / Windows SAPI

### Decision and implementation

- The user selected local Windows SAPI.
- SAPI voice inspection found Microsoft David Desktop and Microsoft Zira Desktop. Zira is the configurable default because it is an installed English female voice.
- Added replaceable TTS backend interfaces, a worker-thread speech engine, interruption/replacement behavior, empty-text handling, failure callbacks, and Qt playback-state bridging.
- Added `scripts/measure_tts.py` for voice inventory and real playback measurements.

### Dependencies

- Added `pywin32==312` only as the Windows COM bridge. No TTS engine package or voice model was added.

### Verification

- Focused TTS/config tests: 9 tests, `OK`.
- Physical SAPI probe: Zira, request-to-start `0.078s`, synthesis `0.062s`, playback `2.818s`, status `completed`, `0` errors, no audio persisted.
- This verifies the local SAPI playback smoke path. Independent human audibility and voice-quality confirmation remain outside the agent's observation.

### Security decisions and deviations

- Speech text and generated audio remain local; no cloud TTS path was added.
- No Ollama model was modified.
- No security or privacy requirement was weakened.

## 2026-10-01 — Phase 4 Speech Recognition / Faster-Whisper

The user selected Faster-Whisper for local/offline STT and approved `base.en`. The replaceable backend, GPU preference with CPU fallback, PTT worker session, and measurement script are implemented.

### Dependencies and model

- Installed `faster-whisper==1.2.1` and its resolved local runtime dependencies.
- Downloaded `base.en` into the user-level Hugging Face cache, outside the repository. No Ollama model was downloaded or modified.

### Verification

- STT unit/integration tests: 5 focused tests, `OK`.
- Full regression suite and compile check are run below before phase close.
- Cold CUDA-first load: 58.918 seconds; warm load: 2.900 seconds.
- CUDA inference was intermittent because `cublas64_12.dll` was unavailable in two probes; one probe succeeded on CUDA. The implementation falls back to CPU `int8` and reports the error.
- Physical microphone smoke test: 3.000 seconds captured, CPU fallback transcription in 1.118 seconds, 378.98 MiB process working set after transcription, real transcript returned, and no raw audio persisted.
- This verifies the local pipeline smoke path, not production accuracy or stable GPU support.

### Security decisions and deviations

- Microphone audio and transcripts stay local; no cloud STT path was added.
- `Hey Siri` remains the intended phrase and wake detection remains disabled; PTT is still required.
- No security or privacy requirement was weakened.

## 2026-11-26 — Phase 9 WinRT Bluetooth continuation

### Investigation and implementation

- Inspected the VS Code-selected Python 3.14 environment. Neither the `winrt` nor `winsdk` projection is installed or importable; no dependency was installed.
- Verified from Microsoft API documentation that `Radio.GetRadiosAsync` enumerates radios, `Radio.State` reads effective state, and `RequestAccessAsync` is for radio control and may prompt. Read-only enumeration does not require that access request.
- Added a conditional read-only Bluetooth status adapter using `GetRadiosAsync` if a projection is available. It reports only enumerated Bluetooth radios whose states parse to known values. Permission denial, missing hardware, unknown state, timeout, and API errors do not yield a verified state.
- Kept Bluetooth enable/disable unavailable and retained existing policy, confirmation, and CommandService routing. No Bluetooth radio operation was invoked.

### Verification

- Mock tests cover permission denial, missing hardware, API errors, known/unknown state parsing, and verified status routing. They exercise the adapter contract, not actual WinRT activation.
- `py -3.14 -m unittest discover -s tests -v` -> 96 tests, `OK`; `py -3.14 -m compileall -q app tests` -> `PASS`.
- Real Windows Bluetooth enumeration/readback remains unverified because the selected interpreter has no WinRT projection. The production status command therefore returns unavailable in this environment.
