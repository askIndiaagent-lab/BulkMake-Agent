# AI Content Department — Creative Studio

A single-click desktop Creative Studio for an artificial-jewellery brand. Ideas, hooks,
scripts, captions, renders, approvals and performance live on this computer: local Python
backend, SQLite, FFmpeg, and **zero paid APIs**.

All twelve sections are implemented and backed by the local API. No screen shows invented
numbers, and no control is decorative.

## Run it

Requirements: Python 3.11+ and Node 18+ (no pip packages, no external services).

```bash
# terminal 1 — backend on http://127.0.0.1:8787
cd backend
python3 -m app.server

# terminal 2 — interface on http://localhost:3000 (proxies /api)
cd frontend
npm install
npm run dev
```

Production-style run from one origin:

```bash
cd frontend && npm run build
cd ../backend && python3 -m app.server    # serves the built UI at http://127.0.0.1:8787
```

A new install starts empty, on the onboarding checklist. To fill it with the sample brand
so every screen has real rows to show (plain content created through the same public API):

```bash
python3 scripts/seed_demo.py
```

Data lives in `backend/data/` (SQLite file, uploads, renders, thumbnails); set
`ACD_DATA_DIR` to move it. Media binaries are expected in `vendor/ffmpeg/`
(`python3 scripts/fetch_ffmpeg.py`); `ACD_FFMPEG` and `ACD_FONTS_DIR` override the paths.

## What each section does

| Section | What is real |
|---|---|
| **Dashboard** | Counts read from the database, readiness checklist, next actions that navigate, this-computer engine status, recent items and activity |
| **Products** | CRUD, material/occasion/price, drag-and-drop photo upload with magic-byte validation, thumbnails |
| **Ideas** | Generate ideas from brand voice + product + trend signals, write hooks/scripts, run quality control, send to Studio |
| **Trends** | Keyword seeds stored locally; fetch pulls keyless public RSS (Google News, Bing News fallback); momentum view over stored signals; errors surfaced verbatim |
| **Competitors** | Competitor records, observations, and analysis of what to borrow or avoid |
| **Campaigns** | Campaign CRUD, goals, channels, linked content |
| **Production Studio** | Scene editing, caption burn-in, reel (1080×1920), post (1080×1350) and story renders through FFmpeg/libass; live job progress from the backend |
| **Approval Queue** | Submit for review, approve/reject with notes, publish transition |
| **Content Library** | Every item and rendered asset, Range-enabled video playback, thumbnails, storage total |
| **Performance** | Manual metric entry per published item and a summary across items |
| **Brand Brain** | Identity, positioning, tone, audience, guardrails (prohibited claims, fidelity rules), caption voice, palette with swatches, visual rules |
| **Settings** | Zero-Cost firewall (with confirmation before disabling), engine status, hardware, local-model recommendation with size and licence, manual install path, media storage, recent jobs |

## Honest engine status

The copy engine is a **deterministic local rules engine** (`rules-v2`). It composes
grammatical copy from the brand profile, the product record and the trend signals, and it
refuses to emit any prohibited claim. It is labelled "No local model installed" in the UI
because that is what it is — it is **not** described as LLM inference anywhere.

Local model inference needs weights this repository does not ship. Settings shows the
recommended model, its download size, required memory and licence, plus the folder to drop
the file into (`{data}/models`); there is no download button because no install endpoint
exists. Every job is queued and executed by the backend; a job that needs a missing model
fails with *"Local model unavailable. Job stopped. No paid API was called."*

Trends need the network for RSS only. When the network is unavailable the fetch job records
the failure and reports it; nothing is fabricated in its place.

### The local model path (Colibri)

[Colibri](https://github.com/JustVugg/colibri) (Apache-2.0) is the one repository this studio
actually executes, and it runs as a **separate local process** — nothing of its C code is
linked or bundled. Start it yourself:

```bash
coli serve --model /path/to/your/model     # OpenAI-compatible API on 127.0.0.1:8000
```

Then the backend (`backend/app/engines/colibri.py`) picks it up automatically:

| Variable | Default | Meaning |
|---|---|---|
| `ACD_COLIBRI_URL` | `http://127.0.0.1:8000` | Engine address. **Loopback only** — any other host is refused in code |
| `ACD_COLIBRI_TIMEOUT` | `300` | Seconds per completion (a cold mixture-of-experts model is slow on its first token) |

With the engine answering, captions are written by the model in `backend/app/agents/model_writer.py`
and then re-checked against the brand's prohibited claims, length, hashtags and links. A reply
that fails a check is thrown away, the rules caption is kept, and the item still says
`rules-v2`. Accepted copy is labelled `colibri:<model>`, so the interface shows which engine
produced which words. With no engine running, everything behaves exactly as before.

Settings → **Backbone repositories** lists all six blueprint repositories with their licence,
the decision taken and what each contributes (`/api/engines/backbone`), including whether the
local engine is answering right now. Only Colibri is executed; the rest are documented design
references because their licences (AGPL-3.0, extra commercial terms, non-commercial style
docs) do not allow shipping their code.

## Desktop app (Windows + macOS)

`desktop/src-tauri/` is a Tauri v2 shell: it starts the bundled backend executable, waits
for the health port, and opens `http://127.0.0.1:8787`. Icons are generated by
`python3 scripts/make_icons.py`. Building installers requires Rust plus the platform
toolchain — see **[`scripts/build-desktop.md`](scripts/build-desktop.md)** for the exact
steps (PyInstaller sidecar, resource staging, icon generation, `tauri build`).

No `.exe`, `.msi` or `.dmg` is committed: a Tauri build cannot be produced without the
Rust toolchain, and the backend must be frozen for the target platform.

## Layout

```
backend/
  app/db.py          SQLite schema, migrations, connection
  app/hardware.py    OS-level hardware detection
  app/models.py      local-model catalogue and recommendation
  app/agents/        creative, quality, research (trends, competitors)
  app/media.py       FFmpeg render pipeline with libass captions
  app/jobs.py        background job runner and progress
  app/server.py      HTTP API, static UI, uploads, validation
  assets/fonts/      Playfair Display + Inter (OFL)
frontend/
  src/api.ts         typed API client
  src/App.tsx        hash router (12 sections)
  src/pages/         one page per section
  src/ui.tsx         shared status, QC panel, job progress
desktop/src-tauri/   Tauri v2 shell, resources, icons
scripts/             fetch_ffmpeg.py, make_icons.py, build-desktop.md
```

## Security rules in force

- Uploads are validated by **magic bytes**, not the declared content type: JPEG, PNG and WebP only.
- 15 MB per-file limit, enforced before the file is written.
- Stored filenames are random UUIDs with an extension derived from the detected type; the original name is a database label, never a path.
- Every path is resolved and must stay inside the data directory — traversal is rejected (including for the static UI).
- The API binds to `127.0.0.1` only and is not exposed to the network.
- All SQL uses bound parameters; JSON bodies are capped at 512 KB.
- No secrets are logged, and the app stores no credentials.

## Zero-cost policy

1. Inference happens on the user's machine.
2. The engine adapter is a single seam; in Zero-Cost Mode only the local adapter can be registered.
3. A failure is reported as a stopped job — never retried on a paid provider.
4. Model installs show size and licence and require explicit confirmation.

## Checks

- `cd frontend && npm run build` — TypeScript (strict) + Vite production build.
- `python3 /tmp/smoke.py` style end-to-end probes cover the API surface: products and
  uploads, ideas/scripts/QC, trends, competitors, campaigns, render pipeline, approvals,
  library, Range requests, performance, overview, activity, zero-cost switch, jobs.

## Docs

- [`REPOSITORY_INTEGRATION_REPORT.md`](REPOSITORY_INTEGRATION_REPORT.md) — audit of the six candidate repositories and what we took from each.
- [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) — licence register for bundled components.
- [`scripts/build-desktop.md`](scripts/build-desktop.md) — desktop packaging.

## Known limitations

- **No model weights are bundled**, so generative LLM copy is unavailable; the deterministic engine is used instead.
- **No installers are committed**; the Tauri shell and packaging steps are complete but a Rust build is required.
- Trends depend on public RSS availability and are attributed to their source; no scraping of logged-in sites.
- Performance metrics are entered manually or imported by the user; no social platform APIs are connected.
