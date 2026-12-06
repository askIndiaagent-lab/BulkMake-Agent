//! Desktop shell for the AI Content Department.
//!
//! The whole product is a local Python backend plus a static React build. This
//! shell starts the bundled backend executable (a PyInstaller build of
//! `backend/`), waits until it answers on 127.0.0.1:8787, then opens that
//! address in a native window. One origin, no CORS, no network access.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::net::{SocketAddr, TcpStream};
use std::process::{Child, Command};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};

const PORT: u16 = 8787;
const BASE_URL: &str = "http://127.0.0.1:8787";
const STARTUP_TIMEOUT: Duration = Duration::from_secs(30);

struct Backend(Mutex<Option<Child>>);

fn backend_ready() -> bool {
    let addr: SocketAddr = match format!("127.0.0.1:{PORT}").parse() {
        Ok(a) => a,
        Err(_) => return false,
    };
    TcpStream::connect_timeout(&addr, Duration::from_millis(400)).is_ok()
}

fn spawn_backend(app: &tauri::AppHandle) -> Result<Option<Child>, String> {
    // A second launch (or a developer's own server) reuses whatever is running.
    if backend_ready() {
        return Ok(None);
    }
    let resources = app.path().resource_dir().map_err(|e| e.to_string())?;
    let exe = if cfg!(windows) {
        resources.join("acd-backend.exe")
    } else {
        resources.join("acd-backend")
    };
    if !exe.is_file() {
        return Err(format!(
            "The bundled backend was not found at {}. Rebuild the app with scripts/build-desktop.md.",
            exe.display()
        ));
    }
    let data = app.path().app_data_dir().map_err(|e| e.to_string())?;
    std::fs::create_dir_all(&data).map_err(|e| e.to_string())?;

    let child = Command::new(&exe)
        .env("ACD_UI_DIR", resources.join("ui"))
        .env("ACD_DATA_DIR", &data)
        .env("ACD_FFMPEG", resources.join("ffmpeg"))
        .env("ACD_FONTS_DIR", resources.join("assets").join("fonts"))
        .spawn()
        .map_err(|e| format!("Could not start the backend: {e}"))?;
    Ok(Some(child))
}

fn main() {
    let app = tauri::Builder::default()
        .setup(|app| {
            let child = spawn_backend(app.handle())?;
            app.manage(Backend(Mutex::new(child)));

            let deadline = Instant::now() + STARTUP_TIMEOUT;
            while !backend_ready() && Instant::now() < deadline {
                std::thread::sleep(Duration::from_millis(250));
            }

            let url: tauri::Url = BASE_URL.parse()?;
            WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
                .title("AI Content Department")
                .inner_size(1380.0, 920.0)
                .min_inner_size(1024.0, 700.0)
                .build()?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("failed to build the AI Content Department window");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            if let Some(state) = app_handle.try_state::<Backend>() {
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(mut child) = guard.take() {
                        let _ = child.kill();
                        let _ = child.wait();
                    }
                }
            }
        }
    });
}
