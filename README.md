# Arcana

Arcana is a Windows desktop assistant with a React interface hosted by Tauri 2 and a local Python service for Gemini chat, on-device speech recognition, conversation history, and persistent memory.

The previous Qt Quick desktop launcher is retained as a fallback while the remaining Qt-only features are ported to the Tauri interface.

## Tauri desktop setup (Windows 11)

Install:

- Node.js 20 or newer
- Python 3.11
- Rust with the MSVC toolchain
- Microsoft C++ Build Tools and Windows SDK
- WebView2 Runtime

From the repository root (the folder containing `package.json`), open **Command Prompt** and install the frontend and Python sidecar dependencies:

```cmd
py -3.11 -m venv .venv-tauri
.venv-tauri\\Scripts\\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements-tauri.txt
npm install
```

Create your private `.env` file by copying `.env.example` and replacing the placeholder with your own Gemini API key:

```text
GEMINI_API_KEY=your_key_here
```

Never commit `.env` or share its contents. If a key was ever committed to a repository, revoke/rotate it in the provider dashboard.

Launch Arcana:

```cmd
npm run tauri:dev
```

The development command automatically generates the Tauri icon set from the tracked `app-icon.svg`, builds the Python sidecar, and starts Tauri. You do not need to create `icon.ico` manually.

Create Windows installers:

```cmd
npm run tauri:build
```

Keep `.venv-tauri` activated when running the Tauri commands. This keeps the Tauri sidecar dependencies separate from the existing Qt environment.

The sidecar build creates `src-tauri/binaries/arcana-service-x86_64-pc-windows-msvc.exe` automatically. It is generated locally and is intentionally not committed. The build script uses the active Python environment, so install `requirements-tauri.txt` into that same environment before running the Tauri commands.

## API key and local data

During development, Arcana reads `GEMINI_API_KEY` from the repository's `.env` file or the process environment. In an installed build, place a `.env` file containing that key in Arcana's per-user application-data directory; the service reads it on startup. Restart Arcana after changing the key.

Tauri stores the local database and settings in its application-data directory rather than the installation folder. Conversation history is kept in `jarvis.db`; preferences are stored in `arcana_settings.json`.

## Current Tauri service endpoints

The local service binds only to `127.0.0.1:8765` and exposes:

- `GET /health` — service and provider readiness
- `GET /messages` — recent conversation history
- `POST /chat` — send a message to Arcana
- `POST /listen` — transcribe one phrase locally with Vosk
- `GET /memories` — list saved memories
- `GET /settings` and `POST /settings` — read and save preferences

Gemini text-to-speech is disabled by default in the Tauri service so ordinary chat does not trigger additional TTS API requests. It can be enabled through the settings endpoint.

## Legacy Qt desktop fallback

The original Qt Quick interface remains available:

```powershell
py -3.11 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe desktop.py
```

The terminal assistant remains available with `venv\Scripts\python.exe main.py`.

## Privacy

Typed chat sends the message, recent conversation history, and relevant saved memories to Gemini. The local database remains on this device. **LISTEN** captures audio only after it is requested; Vosk performs transcription locally and only the recognized text is sent to Gemini when you submit it. The service binds to the loopback interface and is started and stopped with the Tauri application.

The Qt fallback retains its existing Live Talk, wake-word, Google account-connection, weather, and PC audio-meter features. Those Qt-only features are not yet exposed in the Tauri interface.
