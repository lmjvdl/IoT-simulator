//! Tauri desktop shell for the IoT Simulator.
//!
//! Starts the Django backend, waits until it is ready, navigates the webview
//! to the local URL, and shuts the backend down when the app exits.

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager, RunEvent};
use tauri_plugin_dialog::{DialogExt, MessageDialogKind};

struct BackendState {
    child: Mutex<Option<Child>>,
}

fn repo_root_from_manifest() -> PathBuf {
    // desktop/src-tauri → desktop → repo root
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .canonicalize()
        .unwrap_or_else(|_| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../.."))
}

fn python_candidates(repo_root: &Path) -> Vec<PathBuf> {
    let mut candidates = Vec::new();
    if let Ok(explicit) = std::env::var("IOT_SIMULATOR_PYTHON") {
        candidates.push(PathBuf::from(explicit));
    }
    let venv_unix = repo_root.join(".venv/bin/python");
    let venv_win = repo_root.join(".venv/Scripts/python.exe");
    if venv_unix.exists() {
        candidates.push(venv_unix);
    }
    if venv_win.exists() {
        candidates.push(venv_win);
    }
    candidates.push(PathBuf::from("python3"));
    candidates.push(PathBuf::from("python"));
    candidates
}

fn resolve_backend_command(app: &AppHandle) -> Result<(PathBuf, Vec<String>), String> {
    // Packaged builds: look for the PyInstaller binary beside the app / in resources.
    if let Ok(resource_dir) = app.path().resource_dir() {
        for name in ["iot-simulator-backend", "iot-simulator-backend.exe"] {
            let candidate = resource_dir.join(name);
            if candidate.exists() {
                return Ok((candidate, Vec::new()));
            }
            let nested = resource_dir.join("binaries").join(name);
            if nested.exists() {
                return Ok((nested, Vec::new()));
            }
        }
    }

    #[cfg(not(debug_assertions))]
    {
        if let Ok(exe) = std::env::current_exe() {
            if let Some(dir) = exe.parent() {
                for name in ["iot-simulator-backend", "iot-simulator-backend.exe"] {
                    let candidate = dir.join(name);
                    if candidate.exists() {
                        return Ok((candidate, Vec::new()));
                    }
                }
            }
        }
    }

    // Development: run backend/desktop_server.py with the project venv.
    let repo_root = repo_root_from_manifest();
    let script = repo_root.join("backend/desktop_server.py");
    if !script.exists() {
        return Err(format!(
            "Backend entry point not found at {}",
            script.display()
        ));
    }

    for python in python_candidates(&repo_root) {
        if python.is_absolute() && !python.exists() {
            continue;
        }
        return Ok((python, vec![script.to_string_lossy().to_string()]));
    }

    Err("No Python interpreter found for development mode.".into())
}

fn spawn_backend(
    app: &AppHandle,
) -> Result<(Child, thread::JoinHandle<Result<String, String>>), String> {
    let (program, args) = resolve_backend_command(app)?;
    let log_dir = app
        .path()
        .app_log_dir()
        .map_err(|e| format!("Could not resolve log directory: {e}"))?;
    std::fs::create_dir_all(&log_dir).ok();
    let desktop_log = log_dir.join("desktop.log");

    let data_dir = app
        .path()
        .app_data_dir()
        .map_err(|e| format!("Could not resolve app data directory: {e}"))?;
    std::fs::create_dir_all(&data_dir).ok();
    let ready_file = data_dir.join("backend.ready");
    let _ = std::fs::remove_file(&ready_file);

    let mut command = Command::new(&program);
    command
        .args(&args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .env("IOT_SIMULATOR_DESKTOP", "1")
        .env("IOT_SIMULATOR_MODE", "desktop")
        .env("IOT_SIMULATOR_DATA_DIR", &data_dir)
        .env("IOT_SIMULATOR_READY_FILE", &ready_file);

    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }

    let mut child = command.spawn().map_err(|e| {
        format!(
            "Failed to start Django backend ({}): {e}",
            program.display()
        )
    })?;

    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "Failed to capture backend stdout".to_string())?;
    let stderr = child
        .stderr
        .take()
        .ok_or_else(|| "Failed to capture backend stderr".to_string())?;

    let log_path = desktop_log.clone();
    thread::spawn(move || {
        use std::io::Write;
        let reader = BufReader::new(stderr);
        if let Ok(mut file) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&log_path)
        {
            for line in reader.lines().flatten() {
                let _ = writeln!(file, "{line}");
            }
        }
    });

    // Drain stdout into the same log and watch for markers.
    let stdout_log = desktop_log;
    let stdout_signal = std::sync::Arc::new(Mutex::new(None::<Result<String, String>>));
    let stdout_signal_writer = stdout_signal.clone();
    thread::spawn(move || {
        use std::io::Write;
        let reader = BufReader::new(stdout);
        let mut file = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&stdout_log)
            .ok();
        for line in reader.lines().flatten() {
            if let Some(ref mut f) = file {
                let _ = writeln!(f, "{line}");
            }
            if let Some(url) = line.strip_prefix("IOT_SIMULATOR_READY ") {
                *stdout_signal_writer.lock().unwrap() = Some(Ok(url.trim().to_string()));
            } else if let Some(msg) = line.strip_prefix("IOT_SIMULATOR_ERROR ") {
                *stdout_signal_writer.lock().unwrap() = Some(Err(msg.trim().to_string()));
            }
        }
    });

    let ready_handle = thread::spawn(move || {
        let deadline = Instant::now() + Duration::from_secs(60);
        loop {
            if let Ok(url) = std::fs::read_to_string(&ready_file) {
                let url = url.trim().to_string();
                if !url.is_empty() {
                    let _ = std::fs::remove_file(&ready_file);
                    return Ok(url);
                }
            }

            if let Some(result) = stdout_signal.lock().unwrap().take() {
                let _ = std::fs::remove_file(&ready_file);
                return result;
            }

            if Instant::now() > deadline {
                return Err(
                    "Timed out waiting for the Django backend to become ready.".into(),
                );
            }
            thread::sleep(Duration::from_millis(150));
        }
    });

    Ok((child, ready_handle))
}

fn stop_backend(app: &AppHandle) {
    if let Some(state) = app.try_state::<BackendState>() {
        if let Ok(mut guard) = state.child.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

fn show_fatal_error(app: &AppHandle, message: &str) {
    app.dialog()
        .message(message)
        .kind(MessageDialogKind::Error)
        .title("IoT Simulator")
        .blocking_show();
}

fn set_splash_status(app: &AppHandle, message: &str) {
    if let Some(window) = app.get_webview_window("main") {
        let escaped = message.replace('\\', "\\\\").replace('\'', "\\'");
        let script =
            format!("window.__setSplashStatus && window.__setSplashStatus('{escaped}')");
        let _ = window.eval(&script);
    }
}

fn navigate_to_backend(app: &AppHandle, url: &str) -> Result<(), String> {
    let window = app
        .get_webview_window("main")
        .ok_or_else(|| "Main window not found".to_string())?;
    let parsed = url
        .parse::<url::Url>()
        .map_err(|e| format!("Invalid backend URL '{url}': {e}"))?;
    window
        .navigate(parsed)
        .map_err(|e| format!("Failed to open UI: {e}"))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_window_state::Builder::default().build())
        .manage(BackendState {
            child: Mutex::new(None),
        })
        .setup(|app| {
            let handle = app.handle().clone();
            set_splash_status(&handle, "Starting local server…");

            match spawn_backend(&handle) {
                Ok((child, ready_handle)) => {
                    *handle.state::<BackendState>().child.lock().unwrap() = Some(child);

                    let handle2 = handle.clone();
                    thread::spawn(move || {
                        let result = ready_handle
                            .join()
                            .unwrap_or_else(|_| Err("Backend startup thread panicked.".into()));

                        match result {
                            Ok(url) => {
                                set_splash_status(&handle2, "Loading interface…");
                                if let Err(err) = navigate_to_backend(&handle2, &url) {
                                    show_fatal_error(&handle2, &err);
                                    stop_backend(&handle2);
                                    handle2.exit(1);
                                }
                            }
                            Err(err) => {
                                show_fatal_error(
                                    &handle2,
                                    &format!(
                                        "The local Django server failed to start.\n\n{err}\n\nSee desktop.log in the application logs folder for details."
                                    ),
                                );
                                stop_backend(&handle2);
                                handle2.exit(1);
                            }
                        }
                    });
                }
                Err(err) => {
                    show_fatal_error(&handle, &err);
                    handle.exit(1);
                }
            }

            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building IoT Simulator")
        .run(|app_handle, event| {
            if let RunEvent::Exit = event {
                stop_backend(app_handle);
            }
        });
}
