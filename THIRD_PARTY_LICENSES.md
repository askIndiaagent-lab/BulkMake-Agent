# Third-Party Licenses

Licence register for the AI Content Department.

**Status:** Beta. This file lists what is actually present in the project today (all twelve sections implemented, local render pipeline, desktop shell), plus the components planned for later phases with the licence they must be shipped under. It is maintained by hand while the dependency count is small; once builds bundle binaries, a CI step must regenerate it from the packaged artifacts.

**Last reviewed:** 1 December 2026.

## What this build includes

| Component | Version | Licence | How it is used |
|---|---|---|---|
| React | 18.3.x | MIT | UI rendering |
| React DOM | 18.3.x | MIT | UI rendering |
| Vite | 5.4.x | MIT | Build tool (development only, not shipped) |
| TypeScript | 5.6.x | Apache-2.0 | Compiler (development only, not shipped) |
| @vitejs/plugin-react | 4.3.x | MIT | Build tool (development only, not shipped) |
| @types/react, @types/react-dom | 18.3.x | MIT | Type definitions (development only) |
| Python | 3.11+ | PSF-2.0 | Runtime for the local backend |
| Python standard library | — | PSF-2.0 | `http.server`, `sqlite3`, `json`, `uuid`, `shutil` — the entire Phase 1 backend |
| SQLite | bundled with Python | Public Domain | Local database |
| FFmpeg / ffprobe | 7.0.2-static (johnvansickle.com) | **GPL-3.0** (built `--enable-gpl --enable-version3 --enable-libass`) | Caption burn-in, stills, reel/story renders. Invoked as a separate executable, never linked |
| Playfair Display | 2.x | SIL OFL-1.1 | Display font burned into renders, bundled in `backend/assets/fonts/` |
| Inter | 4.x | SIL OFL-1.1 | Body font burned into renders, bundled in `backend/assets/fonts/` |
| Tauri | 2.x | MIT / Apache-2.0 | Desktop shell (`desktop/src-tauri/`) |
| PyInstaller | 6.x | GPL-2.0-or-later **with bootloader exception** | Freezes the backend for the desktop build; the exception permits proprietary bundled apps |

No AI model weights are bundled, and the backend makes no paid or cloud inference calls. Its only network access is optional, keyless RSS reads in the Trends section.

**Colibri is an optional, user-installed engine, not a bundled component.** `backend/app/engines/colibri.py` only makes HTTP requests to `127.0.0.1` by default, and refuses any non-loopback host. Nothing of Colibri (code, binary or weights) is present in this repository, so no Apache-2.0 obligation attaches to this build. If a release later bundles the binary, it must ship Colibri's `LICENSE`, `NOTICE` and `THIRD_PARTY_NOTICES.md`, state that the binary is unmodified, and keep its model weights under their own licence shown before download.

## Planned components and their licences

| Component | Licence | Notes |
|---|---|---|
| Colibri inference engine | Apache-2.0 | **Not bundled.** The adapter is implemented (`backend/app/engines/colibri.py`) and talks to a user-started `coli serve` over loopback. If a release does bundle the binary, ship it unmodified with its `LICENSE`, `NOTICE` and `THIRD_PARTY_NOTICES.md`. |
| Local model weights (e.g. GLM family, OLMoE) | Per model — verify at download | Each family carries its own terms; several are MIT. The setup screen must show the model's own licence and size before the user confirms a download. |
| FFmpeg (release build) | LGPL-2.1+ by default; GPL if built with GPL components | The vendored development binary is the **GPL** johnvansickle static build, used for local development renders. Before distributing installers, either (a) comply with GPL-3.0 for that exact build — ship its licence text and the corresponding source/build configuration, and make the app's FFmpeg invocation replaceable by the user — or (b) swap to an LGPL shared-library build. Record which path the release took. |
| Tauri | MIT / Apache-2.0 | Desktop shell. |
| Whisper-family speech recognition (or equivalent local STT) | MIT (model weights vary) | Word-level timings for captions. Verify the specific weights chosen. |
| Piper TTS | MIT | Local voice-over; verify each voice model's terms separately. |

## Deliberately excluded

| Component | Licence | Reason |
|---|---|---|
| OpenMontage (`calesthio/OpenMontage`) | AGPL-3.0 | Copyleft incompatible with a proprietary installer. |
| Hypit (`hypit-ai/hypit`) | Modified Apache-2.0 with commercial conditions | Custom restrictions on multi-tenant and third-party use. |
| Lemo-Opuscar style documentation | CC BY-NC 4.0 | Non-commercial only; its style text is not copied. |
| Hermes Agent, Oh My Hermes | MIT | Not incompatible, simply not used — see the integration report. |

## Obligations we must meet at release

1. Include this file and the full licence texts of every bundled component in the installer and in an in-app "Licenses" screen.
2. State modifications, if any, to Apache-2.0 components (the plan is to bundle Colibri unmodified).
3. For FFmpeg: the current static binary is GPL-3.0, so a release must either ship the GPL licence text plus the corresponding source and build configuration for that binary, or replace it with an LGPL build. The app always invokes FFmpeg as an external process at a configurable path (`ACD_FFMPEG`), which keeps that choice open.
4. Do not enable GPL-only FFmpeg components without revisiting the distribution model.
5. Show model licences and download sizes before any model download, and never download without explicit confirmation.
6. Add a CI check that fails the build when a dependency with a disallowed licence (AGPL, SSPL, BUSL, or an unknown/custom licence) enters the tree.
