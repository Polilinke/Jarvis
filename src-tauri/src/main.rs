#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::sync::Mutex;
use tauri::{Manager, RunEvent};
use tauri_plugin_shell::{
    process::{CommandChild, CommandEvent},
    ShellExt,
};

struct ArcanaServiceChild(Mutex<Option<CommandChild>>);

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let data_dir = app.path().app_data_dir()?;
            std::fs::create_dir_all(&data_dir)?;
            let data_dir = data_dir.to_string_lossy().into_owned();

            // In development, load the project-root .env. In an installed
            // build, use the user's Arcana app-data .env instead. Never bundle
            // API keys into the sidecar executable or repository.
            let project_root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                .parent()
                .unwrap_or(std::path::Path::new("."));
            let project_env_file = project_root.join(".env");
            let app_data_env_file = std::path::PathBuf::from(&data_dir).join(".env");
            let env_file = if project_env_file.is_file() {
                project_env_file
            } else {
                app_data_env_file
            };
            let env_file = env_file.to_string_lossy().into_owned();
            eprintln!("Arcana launcher: environment file path: {}", env_file);
            eprintln!("Arcana launcher: environment file exists: {}", std::path::Path::new(&env_file).is_file());

            let (mut events, child) = app
                .shell()
                .sidecar("arcana-service")?
                .args(["--host", "127.0.0.1", "--port", "8765"])
                .set_process_group(true)
                .kill_on_drop(true)
                .env("ARCANA_DATA_DIR", data_dir)
                .env("ARCANA_ENV_FILE", env_file)
                .spawn()?;

            app.manage(ArcanaServiceChild(Mutex::new(Some(child))));

            tauri::async_runtime::spawn(async move {
                while let Some(event) = events.recv().await {
                    match event {
                        CommandEvent::Stderr(line) => {
                            eprintln!("Arcana service: {}", String::from_utf8_lossy(&line));
                        }
                        CommandEvent::Terminated(payload) => {
                            eprintln!("Arcana service terminated: {payload:?}");
                        }
                        _ => {}
                    }
                }
            });

            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Arcana");

    app.run(|handle, event| {
        if matches!(event, RunEvent::Exit) {
            if let Some(state) = handle.try_state::<ArcanaServiceChild>() {
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(child) = guard.take() {
                        let _ = child.kill();
                    }
                }
            }
        }
    });
}
