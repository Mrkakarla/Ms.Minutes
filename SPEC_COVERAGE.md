# Specification Coverage

Statuses: `Not started`, `In progress`, `Done`, `Blocked`.

## Build phases

| Phase | Status |
|---|---|
| 1. Project skeleton | Done |
| 2. UI | In progress: orb foundation verified; master window/history/dashboard requirements remain |
| 3. Audio | In progress: PTT foundation verified; continuous/VAD/silence/selection/timeout requirements remain |
| 4. Speech recognition | In progress: local backend smoke-tested; broader provider/streaming requirements remain |
| 5. Text-to-speech | In progress: local SAPI smoke-tested; provider contract and quality confirmation remain |
| 6. Command router | In progress: safe foundation complete; broader master command catalog remains |
| 7. Applications | In progress: Edge open verified; discovery/close/restart/alias/category requirements remain |
| 8. Timers | Done for lifecycle, commands, persistence, voice/desktop notification request, and physical firing; toast visibility and database encryption remain open |
| 9. System controls | In progress: volume/mute and Wi-Fi connection status verified; fixed targets accepted; power mutations unverified; read-only Bluetooth adapter/mock coverage added but unavailable in selected Python environment (no WinRT projection); Wi-Fi radio status/toggles unavailable on this driver |
| 10. Files | Not started |
| 11. Security | Not started |
| 12. Tray | Not started |
| 13. Persistence | Not started |
| 14. Testing | Not started |
| 15. AI (Ollama) | Not started |
| 16. Plugins | Not started |
| 17. Packaging | Not started |

## Addendum sections

| Section | Status |
|---|---|
| A. Rename map | Done for Phase 1; final user-facing string audit is Phase 17 |
| B. Wake-word feasibility gate | Done for decision: push-to-talk selected; future `Hey Siri` detector remains optional |
| C. Local AI via Ollama | Not started |
| D. UI and animation | Done for code-path verification; real-machine visual metrics pending |
| E. Other approved additions | Not started |
| F. Optional ideas | Done: explicitly out of scope unless approved |
| G. Phase notes | In progress: Phase 9 implementation and verification recorded |
| H. Added acceptance tests | Not started |
| I. Source control and publishing | In progress: local repository initialized; final checklist is Phase 17 |

## Acceptance tests from addendum H

| Test | Status |
|---|---|
| 22. Basic commands work with Ollama stopped | Not started |
| 23. Ollama chat has no reasoning text or markdown | Not started |
| 24. Non-loopback Ollama host rejected | Done: Phase 1 config test |
| 25. Changed model digest disables AI | Not started |
| 26. Clipboard instructions treated as data | Not started |
| 27. Permanent delete proposal blocked | Not started |
| 28. Reduced motion respected in every orb state | Done for offscreen code-path verification |
| 29. Real-machine FPS, CPU, and latency reported | Not started |
| 30. No prohibited legacy assistant-name strings | In progress: Phase 3 search is clean; final Phase 17 audit remains |
| 30a. Pre-publish checklist and no remote/push | Not started |

## Missing master-spec references

Detailed unresolved references and phase gates are recorded in `DECISIONS.md`. The unavailable master document is not reconstructed.
