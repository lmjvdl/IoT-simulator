//! Django backend process lifecycle for the IoT Simulator desktop shell.

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager};

const READY_PREFIX: &str = "IOT_SIMULATOR_READY ";
const ERROR_PREFIX: &str = "IOT_SIMULATOR_ERROR ";
const STARTUP_TIMEOUT: Duration = Duration::from_secs(60);

pub struct BackendState {
    pub child: Mutex<Option<Child>>,
    pub url: Mutex<Option<String>>,
}

impl BackendState {
    pub fn new() -> Self {
        Self {
            child: Mutex::new(None),
            url: Mutex::new(None),
        }
    }
}

#[derive(Debug)]
pub enum BackendError {
    Spawn(String),
    Startup(String),
    Io(String),
}

impl std::fmt::Display for BackendError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            BackendError::Spawn(m) | BackendError::Startup(m) | BackendError::Io(m) => {
                write!(f, "{m}")
            }
        }
    }
}

fn repo_root_from_app(app: &AppHandle) -> PathBuf {
    // desktop/src-tauri → repo root is ../../..
    let resource = app
        .path()
        .resource_dir()
        .unwrap_or_else(|_| std::env::current_dir().unwrap_or_else(|_| PathBuf::from(".")));

    // Dev: CARGO_MANIFEST_DIR is desktop/src-tauri
    if let Ok(manifest) = std::env::var("CARGO_MANIFEST_DIR") {
        return PathBuf::from(manifest)
            .parent() // desktop
            .and_then(|p| p.parent()) // repo root
            .map(|p| p.to_path_buf())
            .unwrap_or(resource);
    }
    resource
}

fn resolve_backend_command(app: &AppHandle) -> Result<(PathBuf, Vec<String>), BackendError> {
    let repo = repo_root_from_app(app);

    // Packaged sidecar next to the executable / in resource binaries.
    if !cfg!(debug_assertions) {
        if let Ok(exe) = std::env::current_exe() {
            let dir = exe.parent().unwrap_or(Path::new("."));
            let candidates = [
                dir.join("iot-simulator-backend"),
                dir.join("iot-simulator-backend.exe"),
                dir.join("binaries")
                    .join("iot-simulator-backend"),
                dir.join("binaries")
                    .join("iot-simulator-backend.exe"),
            ];
            for candidate in candidates {
                if candidate.exists() {
                    return Ok((candidate, vec![]));
                }
            }
        }

        // Tauri resource directory layout.
        if let Ok(resource) = app.path().resource_dir() {
            for name in ["iot-simulator-backend", "iot-simulator-backend.exe"] {
                let candidate = resource.join(name);
                if candidate.exists() {
                    return Ok((candidate, vec![]));
                }
            }
        }
    }

    // Development: run the Python entry via the project virtualenv.
    let backend_script = repo.join("backend").join("desktop_server.py");
    if !backend_script.exists() {
        return Err(BackendError::Spawn(format!(
            "Backend script not found at {}",
            backend_script.display()
        )));
    }

    let venv_python = if cfg!(windows) {
        repo.join(".venv").join("Scripts").join("python.exe")
    } else {
        repo.join(".venv").join("bin").join("python")
    };

    let python = if venv_python.exists() {
        venv_python
    } else {
        PathBuf::from(if cfg!(windows) { "python" } else { "python3" })
    };

    Ok((
        python,
        vec![backend_script.to_string_lossy().to_string()],
    ))
}

fn desktop_log_dir(app: &AppHandle) -> PathBuf {
    let dir = app
        .path()
        .app_log_dir()
        .unwrap_or_else(|_| {
            std::env::temp_dir().join("iot-simulator").join("logs")
        });
    let _ = std::fs::create_dir_all(&dir);
    dir
}

pub fn start_backend(app: &AppHandle) -> Result<String, BackendError> {
    let (program, mut args) = resolve_backend_command(app)?;
    let preferred_port = std::env::var("IOT_SIMULATOR_PREFERRED_PORT")
        .ok()
        .unwrap_or_else(|| "8765".into());

    args.push("--host".into());
    args.push("127.0.0.1".into());
    args.push("--port".into());
    args.push(preferred_port);

    let log_dir = desktop_log_dir(app);
    let data_dir = app
        .path()
        .app_data_dir()
        .unwrap_or_else(|_| std::env::temp_dir().join("iot-simulator"));
    let _ = std::fs::create_dir_all(&data_dir);

    let mut command = Command::new(&program);
    command
        .args(&args)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .env("IOT_SIMULATOR_DESKTOP", "1")
        .env("IOT_SIMULATOR_MODE", "desktop")
        .env("IOT_SIMULATOR_DATA_DIR", &data_dir)
        .env("IOT_SIMULATOR_HOST", "127.0.0.1")
        .current_dir(program.parent().unwrap_or(Path::new(".")));

    // Keep Python output out of the frozen/console-less Windows GUI process.
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }

    let mut child = command.spawn().map_err(|e| {
        BackendError::Spawn(format!(
            "Failed to start backend ({}): {e}",
            program.display()
        ))
    })?;

    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| BackendError::Io("Missing backend stdout".into()))?;
    let stderr = child
        .stderr
        .take()
        .ok_or_else(|| BackendError::Io("Missing backend stderr".into()))?;

    let desktop_log = log_dir.join("desktop.log");
    let django_log = log_dir.join("django-stderr.log");

    // Tee stderr to desktop log file.
    let django_log_path = django_log.clone();
    thread::spawn(move || {
        let reader = BufReader::new(stderr);
        if let Ok(mut file) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&django_log_path)
        {
            use std::io::Write;
            for line in reader.lines().flatten() {
                let _ = writeln!(file, "{line}");
            }
        }
    });

    let (tx, rx) = std::sync::mpsc::channel::<Result<String, String>>();
    let desktop_log_for_stdout = desktop_log.clone();
    thread::spawn(move || {
        let reader = BufReader::new(stdout);
        let mut file = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&desktop_log_for_stdout)
            .ok();

        for line in reader.lines().flatten() {
            if let Some(f) = file.as_mut() {
                use std::io::Write;
                let _ = writeln!(f, "{line}");
            }
            if let Some(url) = line.strip_prefix(READY_PREFIX) {
                let _ = tx.send(Ok(url.trim().to_string()));
                // Keep draining stdout so the pipe does not fill.
                continue;
            }
            if let Some(msg) = line.strip_prefix(ERROR_PREFIX) {
                let _ = tx.send(Err(msg.trim().to_string()));
            }
        }
    });

    let deadline = Instant::now() + STARTUP_TIMEOUT;
    let url = loop {
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            let _ = child.kill();
            let _ = child.wait();
            return Err(BackendError::Startup(format!(
                "Backend did not become ready within {} seconds. See {}",
                STARTUP_TIMEOUT.as_secs(),
                desktop_log.display()
            )));
        }

        match rx.recv_timeout(remaining.min(Duration::from_millis(250))) {
            Ok(Ok(url)) => break url,
            Ok(Err(msg)) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(BackendError::Startup(msg));
            }
            Err(std::sync::mpsc::RecvTimeoutError::Timeout) => {
                // Still waiting — ensure process has not exited early.
                match child.try_wait() {
                    Ok(Some(status)) => {
                        return Err(BackendError::Startup(format!(
                            "Backend exited early ({status}). See {}",
                            django_log.display()
                        )));
                    }
                    Ok(None) => continue,
                    Err(e) => {
                        return Err(BackendError::Io(e.to_string()));
                    }
                }
            }
            Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(BackendError::Startup(format!(
                    "Backend stdout closed before ready signal. See {}",
                    django_log.display()
                )));
            }
        }
    };

    if let Ok(mut guard) = app.state::<BackendState>().child.lock() {
        *guard = Some(child);
    }
    if let Ok(mut guard) = app.state::<BackendState>().url.lock() {
        *guard = Some(url.clone());
    }

    // Append a startup breadcrumb for desktop logs.
    if let Ok(mut file) = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(&desktop_log)
    {
        use std::io::Write;
        let _ = writeln!(file, "Desktop shell loaded UI from {url}");
    }

    Ok(url)
}

pub fn stop_backend(app: &AppHandle) {
    if let Ok(mut guard) = app.state::<BackendState>().child.lock() {
        if let Some(mut child) = guard.take() {
            // Graceful terminate, then force-kill if needed.
            #[cfg(unix)]
            {
                let pid = child.id();
                unsafe {
                    libc::kill(pid as i32, libc::SIGTERM);
                }
                let start = Instant::now();
                loop {
                    match child.try_wait() {
                        Ok(Some(_)) => break,
                        Ok(None) if start.elapsed() < Duration::from_secs(5) => {
                            thread::sleep(Duration::from_millis(100));
                        }
                        _ => {
                            let _ = child.kill();
                            let _ = child.wait();
                            break;
                        }
                    }
                }
            }
            #[cfg(not(unix))]
            {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}
