use std::io::{BufRead, BufReader, Write};
use std::process::{Command, Stdio};
use std::sync::Mutex;
use serde_json::{json, Value};
use tauri::Manager;

/// Holds stdin/stdout handles to the long-running Python sidecar process.
pub struct Sidecar {
    stdin: Mutex<std::process::ChildStdin>,
    stdout: Mutex<BufReader<std::process::ChildStdout>>,
}

/// Send one JSON command to the sidecar, return parsed JSON response.
fn send(sidecar: &Sidecar, payload: Value) -> Result<Value, String> {
    let mut line = serde_json::to_string(&payload).map_err(|e| e.to_string())?;
    line.push('\n');

    sidecar
        .stdin
        .lock()
        .unwrap()
        .write_all(line.as_bytes())
        .map_err(|e| e.to_string())?;

    let mut resp = String::new();
    sidecar
        .stdout
        .lock()
        .unwrap()
        .read_line(&mut resp)
        .map_err(|e| e.to_string())?;

    serde_json::from_str(&resp).map_err(|e| e.to_string())
}

#[tauri::command]
fn list_songs(sidecar: tauri::State<Sidecar>) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "list_songs"}))
}

#[tauri::command]
fn get_artist(file: String, sidecar: tauri::State<Sidecar>) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "get_artist", "file": file}))
}

#[tauri::command]
fn organize(
    file: String,
    genre: String,
    artist: String,
    sidecar: tauri::State<Sidecar>,
) -> Result<Value, String> {
    send(
        &sidecar,
        json!({"cmd": "organize", "file": file, "genre": genre, "artist": artist}),
    )
}

#[tauri::command]
fn delete_song(file: String, sidecar: tauri::State<Sidecar>) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "delete", "file": file}))
}

#[tauri::command]
async fn autocue_list(sidecar: tauri::State<'_, Sidecar>) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "autocue_list"}))
}

#[tauri::command]
async fn autocue_check(path: String, sidecar: tauri::State<'_, Sidecar>) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "autocue_check", "path": path}))
}

#[tauri::command]
async fn autocue_load(path: String, sidecar: tauri::State<'_, Sidecar>) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "autocue_load", "path": path}))
}

#[tauri::command]
async fn autocue_analyze(
    path: String,
    sensitivity: String,
    sidecar: tauri::State<'_, Sidecar>,
) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "autocue_analyze", "path": path, "sensitivity": sensitivity}))
}

#[tauri::command]
async fn autocue_save(
    path: String,
    cue_points: Value,
    sidecar: tauri::State<'_, Sidecar>,
) -> Result<Value, String> {
    send(&sidecar, json!({"cmd": "autocue_save", "path": path, "cue_points": cue_points}))
}

fn spawn_sidecar(app: &tauri::App) -> std::process::Child {
    #[cfg(debug_assertions)]
    {
        let _ = app;
        let project_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .unwrap()
            .to_path_buf();
        let python = project_root.join(".venv/bin/python");
        let main_py = project_root.join("sidecar/main.py");
        Command::new(&python)
            .arg(&main_py)
            .current_dir(main_py.parent().unwrap())
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap_or_else(|_| panic!("Failed to start Python sidecar (dev). Is .venv set up? Expected: {}", python.display()))
    }
    #[cfg(not(debug_assertions))]
    {
        let resource_dir = app
            .path()
            .resource_dir()
            .expect("resource_dir not found");
        let python = resource_dir.join(".venv/bin/python");
        let main_py = resource_dir.join("sidecar/main.py");
        Command::new(&python)
            .arg(&main_py)
            .current_dir(resource_dir.join("sidecar"))
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap_or_else(|_| panic!("Failed to start bundled Python sidecar. Expected python at: {}", python.display()))
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            let mut child = spawn_sidecar(app);
            let stdin = child.stdin.take().expect("sidecar stdin unavailable");
            let stdout = BufReader::new(child.stdout.take().expect("sidecar stdout unavailable"));
            app.manage(Sidecar {
                stdin: Mutex::new(stdin),
                stdout: Mutex::new(stdout),
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            list_songs,
            get_artist,
            organize,
            delete_song,
            autocue_list,
            autocue_check,
            autocue_load,
            autocue_analyze,
            autocue_save,
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
