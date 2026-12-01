# AI Content Department — Creative Studio

A single-click desktop Creative Studio for an artificial-jewellery brand: local backend, local AI, local video production, zero paid APIs.

**This repository is Phase 1 of 7.** Read "What is and isn't built" before judging the app.

## What is built and working

| Area | Status |
|---|---|
| Local backend (Python, standard library only) | Working — 127.0.0.1:8787 |
| SQLite database with migrations | Working |
| Product catalogue: create, edit, delete, list | Working |
| Product photo upload, drag-and-drop, magic-byte validation | Working |
| Brand Brain: positioning, tone, prohibited claims | Working |
| Hardware detection: OS, CPU, RAM, GPU, VRAM, disk | Working (reads only what the OS exposes) |
| Zero-Cost Mode firewall with confirmation to disable | Working |
| Activity log | Working |
| React + TypeScript UI shell with all 12 sections | Working |

## What is not built yet

These sections appear in the navigation marked with their phase and show an honest "not available yet" screen. They have no working actions because none of it is fake-able:

- **Ideas, Trends, Competitors** — Phase 3–4 (research agents)
- **Campaigns, Approval Queue, Content Library** — Phase 6
- **Production Studio, Reel rendering** — Phase 5 (needs FFmpeg)
- **Performance analytics** — Phase 7
- **Local AI inference** — Phase 2 (needs Colibri bundled)
- **Tauri desktop shell, Windows/macOS installers** — Phase 2 (needs Rust toolchain)
- **One-click installer** — Phase 7

When Zero-Cost Mode is on and no local model is available, a job stops with: *"Local model unavailable. Job stopped. No paid API was called."* No silent fallback to a hosted model exists anywhere in this codebase.

## Running it

Requirements: Python 3.11+ and Node 18+.

```bash
# Terminal 1 — local backend
cd backend
python3 -m app.server          # http://127.0.0.1:8787

# Terminal 2 — UI
cd frontend
npm install
npm run dev                    # http://localhost:3000, proxies /api to the backend
```

The UI must be served through Vite in development so the `/api` proxy applies. Data lives in `backend/data/` (SQLite file + uploaded images); set `ACD_DATA_DIR` to move it.

Build the UI for production with `npm run build` (output in `frontend/dist`), which is what Tauri will load in Phase 2.

## Layout

```
backend/
  app/db.py          SQLite schema, migrations, connection
  app/hardware.py    OS-level hardware detection
  app/server.py      HTTP API, validation, uploads
  data/              SQLite database + product images (git-ignored)
frontend/
  src/api.ts         typed API client
  src/App.tsx        navigation shell
  src/pages/         Dashboard, Products, Brand, Settings, ComingSoon
```

## Security rules in force

- Uploads are validated by **magic bytes**, not the declared content type: JPEG, PNG and WebP only.
- 15 MB per-file limit, enforced before the file is written.
- Stored filenames are random UUIDs with an extension derived from the detected type; the user's original name is kept only as a database label, never as a path.
- Every path is resolved and must stay inside the data directory — traversal is rejected.
- The API binds to 127.0.0.1 only and is not exposed to the network.
- All SQL uses bound parameters.
- No secrets are logged, and the app stores no credentials.

## Zero-cost policy

The product may never bill the user's AI account. Therefore:

1. Inference happens on the user's machine.
2. The engine adapter is a single seam; in Zero-Cost Mode only the local adapter can be registered.
3. A failure is reported as a stopped job — never retried on a paid provider.
4. Model downloads show size and licence and require explicit confirmation.

## Docs

- [`REPOSITORY_INTEGRATION_REPORT.md`](REPOSITORY_INTEGRATION_REPORT.md) — audit of the six candidate repositories and what we took from each.
- [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) — licence register for bundled and planned components.

## Roadmap

| Phase | Scope |
|---|---|
| 1 ✅ | UI shell, database, products, Brand Brain, hardware detection, zero-cost firewall |
| 2 | Tauri shell, Colibri integration and model manager, installers |
| 3 | Trend and competitor research from free/open sources |
| 4 | Idea generation, scripts, hooks |
| 5 | FFmpeg production pipeline, Reels, captions |
| 6 | Campaigns, approvals, content library |
| 7 | Performance analytics, one-click packaging |
