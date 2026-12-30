# Decisions

## APPROVED SPEC — Siri Edition

**Date:** 2026-10-01

The user-approved `SIRI_SPEC_ADDENDUM.md` is the specification amendment for this build. It defines the Siri identity, local Ollama integration, UI and acceptance requirements, and local-only Git publishing. The supplied addendum remains separate from this decision log; the unavailable original master document is not reconstructed or edited.

## Verified environment — Phase 1

- Workspace: `D:\siri`; initially empty and not a Git repository.
- OS: Windows 11 Home Single Language, build `10.0.26200`.
- Python: `3.14.0`; no virtual environment existed at session start.
- Hardware: `16,869,351,424` bytes RAM; NVIDIA GeForce RTX 4050 Laptop GPU and Intel UHD Graphics detected.
- Git: `2.52.0.windows.1`; no remote exists at initialization.
- Ollama: installed at the user's local program path; `ollama list` showed `nova-qwen:latest` (`11d4cb209de3`) and `qwen3:1.7b` (`8f68893c685c`).
- Ollama model storage: `OLLAMA_MODELS=D:\OllamaModels` was present in the environment.
- `ollama show nova-qwen:latest --modelfile` exposed a Qwen-style template, `num_ctx 4096`, temperature `0.6`, `top_k 20`, `top_p 0.95`, and no explicit custom system prompt. The base model cannot be identified from the generated blob path alone, so it is intentionally not inferred. Full model inspection belongs to Phase 15.
- `openwakeword` and `pytest` were not installed. Phase 1 uses only the Python standard library; the wake-word dependency must be evaluated at Phase 3.

## UNRESOLVED REFERENCE — cited sections from unavailable master spec

The original master build prompt was not supplied. References to its behavior are not guessed or implemented. Before the phase that depends on each reference, obtain the missing detail from the user or resolve it from an approved addendum:

- Phase 2/UI: §34–38, §41, §81–84, §108, §160.
- Phase 3/audio and wake word: §1, §42–43, §162, §167–168, §181.
- Command, security, and validation phases: §19, §23, §26–27, §50–62, §113, §115, §127, §157, §169, §185, §190–191, §193, §198, §200, §202–207.
- AI phase: §40, §51, §59, §75, §119, §122–125, §129, §132, §136, §145, §152, §157, §169, §184, §198.
- Packaging, persistence, and project process: §94, §97–98, §101, §133, §138, §141, §143, §153, §210.

This list records a dependency boundary, not invented requirements. Security-related references must be clarified before implementation if the addendum does not fully define them.

## Phase 3 wake-word feasibility record

The Phase 3 feasibility inspection was performed on 2026-10-01. `openwakeword` was not installed, but release `0.6.0` was inspected from its published wheel without installing it. Its published model list contains several technical wake models but no `Hey Siri` model and no bundled downloaded wake model files. Therefore a bundled `Hey Siri` model is not available based on the inspected release.

The user approved Option 3 on 2026-10-01:

- Push-to-talk is the temporary activation mechanism, using `CTRL+ALT+S`.
- The intended final wake phrase is exactly `Hey Siri`.
- Wake-word detection is disabled until a real, verified model exists.
- Custom `Hey Siri` detector training is a future optional task, not a Phase 3 blocker.
- No alternate wake phrase is substituted.

The overlap with nearby Apple devices must be considered when a future detector is evaluated. Push-to-talk remains required.

## APPROVED DECISION — Phase 3 push-to-talk

The Phase 3 audio architecture is modular: `AudioInput`, `PushToTalkController`, `WindowsPushToTalkHotkey`, and `WakeWordDetector` are separate boundaries. The disabled detector is the safe default; no model is downloaded, trained, altered, or enabled. Raw microphone frames exist only during an active PTT session and are not stored or logged.

## APPROVED DECISION — Phase 4 Faster-Whisper backend

The user selected Faster-Whisper as Siri's local/offline STT backend. Microphone audio and transcripts remain local; no cloud speech service or Windows cloud speech service is a primary backend. The backend is replaceable, consumes the existing PTT audio interface, emits final transcripts through a worker boundary, and never receives wake-word activation while detection is disabled.

## Phase 4 model-selection gate

Before downloading any model, the available options were inspected. The official Whisper model guidance lists English-only `tiny.en` at 39M parameters and about 1 GiB VRAM, `base.en` at 74M and about 1 GiB, and `small.en` at 244M and about 2 GiB. The machine was measured at 15.71 GiB RAM, 6141 MiB total GPU memory with 5920 MiB free on the RTX 4050 Laptop GPU, and 142.94 GiB free on `D:`.

The user approved `base.en`. It is the smallest option judged reasonable for English voice commands and transcript quality on this machine, while staying near the low resource tier. `tiny.en` is smaller but has a weaker accuracy tradeoff; `small.en` is a later opt-in if real tests show `base.en` is insufficient.

## Phase 4 measured results — 2026-10-01

- Installed `faster-whisper==1.2.1`, `ctranslate2==4.8.2`, `av==19.0.0`, `tokenizers==0.23.2`, `onnxruntime==1.30.0`, and required support packages. The project directly pins only Faster-Whisper; pip resolved the runtime dependencies.
- Initial cold CUDA-first model load: 58.918 seconds; local cache growth: 0.138 GiB.
- Warm CUDA-first load: 2.900 seconds; process working set after load: 228.85 MiB; whole-GPU memory reading: 233 MiB.
- CUDA inference was not consistently usable: two probes reported `RuntimeError: Library cublas64_12.dll is not found or cannot be loaded`; one intermediate probe completed on CUDA in 0.195 seconds. The backend therefore keeps the measured CPU fallback mandatory and visible rather than claiming stable GPU support.
- Final physical microphone smoke test: 3.000 seconds captured from the default Windows microphone; CPU `int8` fallback selected; transcription took 1.118 seconds including fallback work; process working set after transcription was 378.98 MiB; GPU memory reading was 75 MiB; language was `en`; a real transcript was produced; raw audio was not persisted.
- These are smoke-test measurements, not a quality benchmark. One short utterance was transcribed and may contain recognition errors; longer accuracy testing remains future work.

## Phase 5 text-to-speech decision gate — resolved

The supplied addendum defines a SPEAKING orb state and says TTS output level may drive animation, but did not define the TTS backend, voice, offline/privacy boundary, model or resource policy, playback API, interruption behavior, or fallback behavior. The user resolved this gate by selecting local Windows SAPI; the implementation and measurements are recorded below.

Possible local paths requiring an explicit user decision are:

1. Windows SAPI through a local Python wrapper, using installed system voices and no model download.
2. Piper local synthesis with a user-selected voice model, requiring a model download and additional storage.
3. Another explicitly approved local backend with its voice and resource policy documented first.

The selected backend must be replaceable, keep text and audio local, expose playback cancellation and errors, and provide output-level data when available without logging sensitive speech content.

## APPROVED DECISION — Phase 5 Windows SAPI

The user selected Windows-native SAPI. No alternate TTS engine or voice model is installed or downloaded. The selected voice remains configurable through `[tts].voice_name`; the inspected-machine default is Microsoft Zira Desktop because SAPI actually exposed it as an English (United States), female, adult Microsoft 11.0 voice. Microsoft David Desktop is also installed as an English (United States), male, adult Microsoft 11.0 voice. Both expose locale `409` through the SAPI API.

`SpeechEngine` is non-blocking and worker-owned. Empty text is ignored, a new request interrupts current playback and replaces pending speech, `stop()` interrupts without queuing, and backend failures emit an error without claiming speaking state. SAPI `WaitUntilDone` is used so completion reflects actual playback completion rather than merely a successful method call.

## Phase 5 measured results — 2026-10-01

- Installed only `pywin32==312` as the COM bridge to the existing Windows SAPI; Piper, Coqui, edge-based, and other TTS engines were not installed.
- Voice inventory: Microsoft David Desktop (Male, Adult, English United States, locale `409`, Microsoft, version `11.0`); Microsoft Zira Desktop (Female, Adult, English United States, locale `409`, Microsoft, version `11.0`).
- Physical SAPI probe selected Zira and returned `started_callback`, request-to-start `0.078s`, synthesis `0.062s`, playback `2.818s`, status `completed`, and `0` errors.
- The probe persisted no audio. The SAPI completion callback proves the local playback call completed on the Windows machine; independent human confirmation of what was heard is not available to this agent, so this is a physical playback smoke test rather than an audibility or voice-quality certification.

## APPROVED DECISION — Phase 6 command-routing foundation

The user approved proceeding from the authoritative session context. The foundation implements only the command names explicitly present in the supplied context: `OPEN_APPLICATION` for the named Edge acceptance path, `SET_TIMER` for the named timer acceptance path, `DELETE_PERMANENT`, and `EMERGENCY_STOP`. No later-phase command was added. The deterministic parser, typed intent schema, independent policy validator, confirmation result, executor contract, verification result, and UI-independent command service are separate boundaries.

Risk semantics are explicit: safe/low/medium/high/critical levels; the current catalog marks application opening and timers low, and permanent deletion and emergency stop critical. Permanent deletion from a direct transcript requires double confirmation; a model proposal is denied; protected system, registry, credential, SSH, wallet, and password targets are denied before confirmation. Emergency stop has no confirmation requirement in the catalog and remains a distinct intent for the independent stop path. Unknown or malformed input asks for clarification and cannot execute.

No executor, shell bridge, PowerShell bridge, arbitrary Python execution, filesystem action, registry action, network action, or LLM route was added. The unavailable master specification may still contain additional exact catalog entries or confirmation wording; those remain future gaps and are not invented here.

## APPROVED DECISION — Phase 7 applications

The supplied context explicitly names `open Edge`; no broader application catalog was available. Phase 7 therefore implements only the approved Edge target. Discovery checks the three standard Windows installation roots and requires the resolved executable to be the existing `Microsoft\\Edge\\Application\\msedge.exe` file under one of those roots. The executor accepts exactly one typed application parameter, supplies exactly one executable argument, uses `shell=False`, and never accepts caller-provided arguments or PATH lookup.

The actual machine discovery found Edge at `C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe`. A real launch through `CommandService` returned `OPEN_APPLICATION`, policy `ALLOW`, execution `COMPLETED`, and verification `VERIFIED`. No timer, system-control, filesystem, LLM, plugin, or packaging implementation was added.

## APPROVED DECISION — Phase 8 timers

The recovered master requires multiple timers, stable IDs, countdown/remaining time, pause/resume, cancellation, completion voice and desktop notification, and persistence where appropriate. Phase 8 now implements these through the existing command/policy/executor boundary. Timer state is persisted in a local SQLite database, with encryption-at-rest remaining a later persistence/security concern; timer records contain no speech or personal content.

Supported timer commands are `SET_TIMER`, `CANCEL_TIMER`, `SHOW_TIMERS`, `TIMER_REMAINING`, `PAUSE_TIMER`, and `RESUME_TIMER`. When multiple timers exist, an omitted ID is rejected as ambiguous rather than guessing. The executor returns structured IDs, remaining time, status, and list data. Completion callbacks are queued to the Qt thread and fan out to local SAPI voice and a Windows desktop notification request.

Physical Windows verification on 2026-10-01 routed a one-second timer through `CommandService`: intent `SET_TIMER`, policy `ALLOW`, execution `COMPLETED`, verification `VERIFIED`, callback fired, and final status `FIRED`. The integrated notification probe returned `timer_status: FIRED`, `voice_completion_callback: True`, and `desktop_notification_requested: true` with no tray-icon warning. The agent cannot visually confirm the toast appeared on screen.

## SPECIFICATION RECONCILIATION — Master DOCX recovered 2026-10-01

The filesystem contains the previously inspected master DOCX copy at 68,568 bytes, matching the supplied attachment size, but not the corrected `(3)` filename. Its relevant Phase 1-8 sections and cross-cutting sections were read read-only. The supplied addendum remains authoritative where it conflicts.

### Previously recorded phases requiring correction

- Phase 1: the skeleton/config/logging foundation is present. Required installation, security, command-reference, troubleshooting, privacy, and development documentation remains outstanding.
- Phase 2: the orb foundation is present; master command history, dashboard, and wider window/tray surfaces remain incomplete or belong to later phases.
- Phase 3: push-to-talk capture is present; continuous listening, microphone selection, voice activity/silence detection, command timeout, and physical hotkey verification remain missing or unverified.
- Phase 4: local replaceable recognition and a physical smoke test exist; broader provider/streaming requirements remain, while cloud STT is excluded by addendum/user decision.
- Phase 5: local SAPI playback is physically smoke-tested; audibility/quality confirmation is limited and cloud/alternate engines remain out of scope by user decision.
- Phase 6: the typed/policy foundation exists, but the master command catalog is substantially broader; later-phase intents remain intentionally unimplemented.
- Phase 7: only Edge open is implemented and physically launched; application close/restart, broader discovery, aliases, and categories remain outstanding.
- Phase 8: the correction added persistence, countdown, pause/resume, cancel/list commands, and voice/desktop notification requests; toast visibility and database encryption remain open.

### Phase 9 scope and implementation decision

Master sections 4-6 require volume up/down/set/mute, lock, sleep, restart, shutdown/cancel, Settings, Task Manager, Bluetooth settings/status/toggle/devices, and Wi-Fi settings/status/safe controls. Dangerous operations require confirmation; state changes must be verified; passwords must never be spoken or logged.

The Phase 9 implementation uses fixed Windows APIs and fixed targets. The user-provided risk matrix takes precedence where more specific than the master: lock/sleep and radio toggles are medium/single-confirmation; restart/shutdown are high/single-confirmation; volume/mute/settings/Task Manager and cancel-shutdown are low/no-confirmation. Confirmation IDs are bound to one pending action, single-use, and expire after 30 seconds. Executors require a sealed `ConfirmationGrant` minted only after the pending token is consumed. Bare affirmative text is not confirmation; DOUBLE policy actions retain two separate confirmations. Restart/shutdown schedule with a 60-second grace and can be cancelled.

Bluetooth status and radio toggles are unavailable because no approved WinRT radio projection is installed. Wi-Fi connection status is implemented through `WlanEnumInterfaces` and reports interface connection state only. The actual Realtek adapter's `WlanQueryInterface` radio-state response was successful but contained `dwNumberOfPhys = 0`, so Wi-Fi radio on/off and toggles are unavailable and fail closed. Wi-Fi settings remain available. No shell fallback was used. Lock, sleep, restart, shutdown, cancellation, and radio mutation were not run physically. Power/lock APIs report request acceptance with verification `NOT_RUN`; volume/mute readback and Wi-Fi connection-state readback are verified.

The Core Audio dependency is pinned as `pycaw==20260927` with `comtypes==1.4.17`. These packages had been installed earlier in this work before the current instruction required approval for new dependency installation; this Phase 9 pass installed no additional package. The 5-point volume step is a low-risk local choice because the master did not prescribe a step size.

## Phase 9 verification record — 2026-10-01

- Focused system-control and WLAN adapter tests: 34 passed.
- Full suite: 88 tests passed; `compileall` passed; system-control and router/security boundary scans were clean; the prohibited-name scan was clean.
- Physical Windows audio check: original master volume `100%`, mute `False`; volume up/down/set and mute/unmute each read back successfully; values restored to `100%`, mute `False` in cleanup.
- Fixed Settings, Task Manager, Bluetooth Settings, and Wi-Fi Settings targets returned successful ShellExecute acceptance. A Task Manager process was observed after launch. Settings UI foreground visibility was not independently confirmed.
- Physical read-only WLAN query returned policy `ALLOW`, execution `COMPLETED`, verification `VERIFIED`, interface `Realtek 8852BE Wireless LAN WiFi 6 PCI-E NIC`, connection state `connected`. The radio-state API returned zero physical-radio entries, so no radio switch state was inferred.
- Physical Bluetooth status was unavailable; no Bluetooth state or radio was modified.
- No lock, sleep, restart, shutdown, shutdown-cancel, Bluetooth radio, or Wi-Fi radio state change was physically invoked.
- Power/lock methods report request accepted with verification `NOT_RUN`; final state is not independently observable. Radio status/control returns unavailable because no verified radio API adapter is implemented.
- pycaw/comtypes were already installed earlier before the current explicit approval constraint was given; this phase did not install more packages. Both exact versions are now pinned for reproducible setup.

## Phase 9 native WLAN continuation — 2026-11-26

The system WLAN API was queried read-only. Windows enumerated the Realtek 8852BE as a connected Native 802.11 interface; `WlanEnumInterfaces` returned the connection state `connected` and this was reported as verified. `WlanQueryInterface` returned success but `dwNumberOfPhys=0`; radio on/off cannot be verified for this device, so native WLAN toggles remain blocked. Bluetooth radio status/toggle remains unavailable without an approved WinRT projection. No radio state was changed in this continuation.

## Phase 9 WinRT Bluetooth investigation — 2026-11-26

- The selected VS Code Python environment is Python 3.14 at `C:\Users\uzeri\AppData\Local\Programs\Python\Python314\python.exe`. Pylance import resolution and a runtime `find_spec` probe found neither `winrt` nor `winsdk`; no additional packages were installed.
- Microsoft documents `Radio.GetRadiosAsync` as returning a snapshot of available radios and `Radio.State` as their current effective state. `Radio.RequestAccessAsync` requests permission for radio control, may prompt on first use, and is not required for enumeration or state reads.
- References: [Radio.GetRadiosAsync](https://learn.microsoft.com/en-us/uwp/api/windows.devices.radios.radio.getradiosasync), [Radio.State](https://learn.microsoft.com/en-us/uwp/api/windows.devices.radios.radio.state), [Radio.RequestAccessAsync](https://learn.microsoft.com/en-us/uwp/api/windows.devices.radios.radio.requestaccessasync).
- Added an optional read-only WinRT adapter behind the existing `CommandService` and status intent. It does not call `RequestAccessAsync` or any radio mutation method. The app's current interpreter has no projection, so Bluetooth status remains unavailable and no state is reported.
- Mock tests cover enumeration permission denial, missing Bluetooth hardware, API failure, known/unknown state parsing, and command-service reporting. These do not verify real WinRT activation or physical hardware.
- Bluetooth enable/disable remain unavailable; confirmation/policy behavior is unchanged. No physical Bluetooth state was changed.

### Conflicts and authority resolutions

- The master’s former identity and wake phrase/shortcut are overridden by the Siri addendum: Siri, `Hey Siri`, and `CTRL+ALT+S`.
- Optional cloud/STT/TTS language is narrowed by the addendum and user decisions to local processing for the implemented speech phases.
- The broader application and timer requirements are not overridden; their remaining gaps are recorded above and in coverage.

## Phase 1 implementation choices

- TOML is parsed with standard-library `tomllib`; configuration is validated before any future service startup.
- Non-loopback Ollama hosts are rejected at configuration validation time. No network client is present in Phase 1.
- Runtime dependencies remain empty to honor the zero-budget constraint and avoid adding packages before their phase requires them.
- Tests use `unittest` from the standard library because `pytest` is not installed and is unnecessary for this phase.
- Logs use JSON lines and size-limited rotating handlers. Secret-like keys and token/card-number patterns are redacted before writing.
- Git was initialized locally after verification. No remote was configured, no commit was created before user approval, and no push was attempted.
- Phase 2 dependency vetting selected `PySide6==6.11.2`: the exact release was available as a Windows wheel, installed successfully, and used by the passing offscreen tests. No additional runtime or test dependency was added.
- Phase 3 dependency vetting selected `sounddevice==0.5.6`: the exact Windows wheel was available and installed successfully. The Windows hotkey uses the standard library rather than adding a global-key package.
- PortAudio device enumeration on 2026-10-01 showed available Windows microphone inputs, including the Intel microphone array. Enumeration is not treated as proof that recording works; no stream was opened in this session.

## Scope and security

Phase 1 contained no voice, audio, UI, network, Ollama, hardware, file-operation, registry, confirmation, or command-execution implementation. Phase 2 adds only the PySide6 visual shell and synthetic gallery. Phase 3 adds PTT microphone plumbing with wake detection disabled. No security non-negotiable was disabled or bypassed.
