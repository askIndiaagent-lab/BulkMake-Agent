# Building the desktop app (Windows + macOS)

The studio ships as a native window that runs the whole product on the user's computer:
one Python backend (SQLite, FFmpeg, local files) and the built React interface, served
from `http://127.0.0.1:8787`. Nothing leaves the machine.

The shell lives in `desktop/src-tauri/` (Tauri v2, Rust). It starts the bundled backend,
waits for the health port, and opens `127.0.0.1:8787`.

> A Tauri build needs Rust, the platform toolchain and network access for crates. This
> repository does not include a prebuilt `.exe`, `.msi` or `.dmg`; produce them with the
> steps below on the machine you want to ship from. Windows installers must be built on
> Windows (or with `tauri build --runner cargo-xwin`) and macOS installers on macOS.

## 1. Prerequisites

| Need | Windows | macOS |
| --- | --- | --- |
| Rust 1.77+ | https://rustup.rs (`x86_64-pc-windows-msvc`) | https://rustup.rs (`aarch64-apple-darwin` / `x86_64-apple-darwin`) |
| C++ build tools | Visual Studio Build Tools, "Desktop development with C++" | `xcode-select --install` |
| Node 20+ | https://nodejs.org | https://nodejs.org |
| Python 3.11+ | https://python.org (tick "Add to PATH") | `brew install python` |
| Tauri CLI | `npm i -D @tauri-apps/cli@^2` | same |

WebView2 is required on Windows 10; it is included in Windows 11 and installed by the
NSIS installer if missing.

## 2. Build the interface once

```bash
cd frontend
npm ci
npm run build          # writes frontend/dist
```

## 3. Package the backend as a single executable

Run from the repository root, with a clean virtual environment:

```bash
python -m pip install --upgrade pyinstaller
python -m PyInstaller \
  --noconfirm --clean --onefile \
  --name acd-backend \
  --add-data "backend/assets:assets" \
  --collect-submodules app \
  --paths backend \
  backend/app/__main__.py
```

On Windows use `--add-data "backend/assets;assets"`. If `backend/app/__main__.py` does not
exist, point PyInstaller at a two-line entry file instead:

```python
# backend/run_backend.py
from app.server import main

main()
```

The result is `dist/acd-backend` (`dist\acd-backend.exe` on Windows).

## 4. Stage the resources the shell ships

```
desktop/src-tauri/resources/
  acd-backend            # step 3 output
  ui/                    # copy of frontend/dist
  ffmpeg/                # vendor/ffmpeg binaries for this platform
  assets/fonts/          # backend/assets/fonts (Playfair Display + Inter, OFL)
```

Commands:

```bash
mkdir -p desktop/src-tauri/resources/ui desktop/src-tauri/resources/ffmpeg desktop/src-tauri/resources/assets
cp -r frontend/dist/. desktop/src-tauri/resources/ui/
cp -r backend/assets/fonts desktop/src-tauri/resources/assets/
cp vendor/ffmpeg/ffmpeg vendor/ffmpeg/ffprobe desktop/src-tauri/resources/ffmpeg/   # add .exe on Windows
chmod +x desktop/src-tauri/resources/acd-backend desktop/src-tauri/resources/ffmpeg/ffmpeg desktop/src-tauri/resources/ffmpeg/ffprobe
```

`resources/ffmpeg` must contain the binaries for the platform being built — fetch them
with `python3 scripts/fetch_ffmpeg.py` on that platform first.

## 5. Generate the remaining platform icons

The repository ships PNGs and a Windows `.ico` (`scripts/make_icons.py`). For macOS add
`icon.icns` once:

```bash
cd desktop
npx @tauri-apps/cli icon src-tauri/icons/source.png
```

Then set `bundle.icon` in `tauri.conf.json` to the list the command prints (it includes
`icons/icon.icns`).

## 6. Build the installer

```bash
cd desktop/src-tauri
npx @tauri-apps/cli build
```

Outputs:

- Windows: `desktop/src-tauri/target/release/bundle/nsis/*.exe`, `.../msi/*.msi`
- macOS: `desktop/src-tauri/target/release/bundle/dmg/*.dmg`, `.../macos/*.app`

For a signed build, set the usual Apple/Windows signing variables before the last step.

## 7. What the installed app does on first run

1. Creates its data folder in the OS app-data directory
   (`%APPDATA%\studio.aurelia.contentdepartment` / `~/Library/Application Support/studio.aurelia.contentdepartment`).
2. Creates and seeds the SQLite database there (brand, products, ideas, campaigns).
3. Detects CPU, RAM, free disk and GPU; recommends a local model and shows its size.
4. Opens the studio with Zero-Cost Mode on. No account, no key, no network call.

## 8. Uninstall

Delete the app, then delete the app-data folder above to remove the database, uploads and
renders. Nothing is stored anywhere else.

## Known limits of this packaging

- Model inference is not bundled: the weights are gigabytes and depend on the machine.
  Settings shows the recommended model, its size and the folder to place it in, and says
  plainly when no model is installed (the copy engine then reports `rules-v2`).
- The local server binds to `127.0.0.1` only; one instance runs at a time (a second launch
  reuses the running backend).
- The render pipeline needs the bundled `ffmpeg`/`ffprobe`; if they are missing the app
  reports exactly that instead of failing silently.
