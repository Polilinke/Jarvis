# Arcana

Arcana is a Windows desktop assistant with a React interface hosted by Tauri 2 and a local Python service for Gemini chat, on-device speech recognition, conversation history, and persistent memory.

The Tauri interface uses a unified chat workspace with a macOS-inspired animated top dock, local conversation history, saved memories, accent-colour customisation, microphone input, and selectable British male / Russian male Windows speech voices. The previous Qt Quick desktop launcher is retained as a fallback.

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
- `GET /conversations`, `POST /conversations` — list and create separate chats
- `GET /conversations/{id}/messages` — load one chat
- `PATCH /conversations/{id}`, `DELETE /conversations/{id}` — rename or delete a chat
- `GET /messages` — compatibility endpoint for recent messages
- `POST /chat` — send a message to a selected conversation
- `POST /listen` — transcribe one phrase locally with Vosk
- `GET /voices` — report installed Windows speech voices
- `POST /speak` — test the selected local speech voice
- `GET /memories` — list saved memories
- `GET /settings` and `POST /settings` — read and save preferences

Spoken replies use Windows System.Speech locally and do not make an additional Gemini TTS request. Arcana looks for an installed English (United Kingdom) male voice or Russian (Russia) male voice. If one is missing, install the corresponding speech voice under Windows Settings → Time & language → Speech, then restart Arcana. Microphone input uses browser speech recognition when the WebView provides it and falls back to the bundled Vosk offline recognizer when possible.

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


## Arcana 2.0 workspace modules

The current desktop branch includes persistent tasks with one-time, daily and weekly Windows Task Scheduler reminders; a Google News RSS reader with topic, keyword and publisher filters; a web-search page; weather lookup through Open-Meteo; a safe arithmetic calculator; a world clock; and a unit converter. Tasks are stored in the local SQLite database. On Windows, reminders are registered with Task Scheduler so they can run while Arcana is closed (the user must be signed in for Windows toast notifications to appear). News, web search and weather require an internet connection.

The Desktop page reports CPU, memory, disk, battery, network totals, process count, boot time and CPU core/thread counts. Its quick-launch buttons are restricted to Calculator, Notepad, Paint, Explorer and Windows Settings; Arcana does not accept arbitrary shell commands from the UI. The Appearance page supports a local wallpaper, dimming and blur controls. Conversation history has a title/preview search field. The existing Memory page exposes locally saved assistant memories, and the Voice page retains the installed Windows speech profiles and spoken replies.

The Integrations page currently provides safe web shortcuts; Gmail, Calendar, Drive, Docs, Tasks and Instagram OAuth/API access is not connected yet. The Search page uses DuckDuckGo's HTML results endpoint; availability and result formatting depend on that service. The Remote page is a secure-access placeholder: remote screen viewing/control and native screen capture are deliberately not exposed until authenticated device pairing, encrypted transport, explicit session consent and a tested capture/control implementation are available. Desktop status currently reports system metrics only and does not record or capture the screen.


## Arcana intelligence and hardware monitoring

The desktop branch now includes source-grounded AI web search and news briefings. Search results retain their original publisher links; generated summaries are constrained to the retrieved titles and snippets and link back to the cited sources. Open the original reporting for full context because result snippets are not full articles.

The AI page lets you choose a Gemini model, configure an ordered fallback list, and enable automatic routing that tries configured fallback models first for longer or research-heavy prompts. Model IDs must be available to your Google AI Studio account; quotas, regional availability and billing are controlled by Google. No provider key is stored in the repository.

Saved memories can be edited or deleted in the Memory page. Retrieval ranks matching saved facts by phrase, token and partial-word overlap. Conversation history supports renaming, deletion, searching and moving conversations into named folders.

The Voice page includes an optional "Arcana" wake-word listener. It uses continuous WebView speech recognition while the app is open and the user has explicitly enabled it. Support depends on the installed WebView speech-recognition service; the offline Vosk fallback remains one-shot and does not provide an always-on wake-word engine.

The Desktop page refreshes CPU, RAM, battery, storage volumes, network totals and process count every five seconds. GPU name/utilization is read from Windows GPU performance counters where available, with an NVIDIA nvidia-smi fallback. Integrated GPU counters and GPU memory values are driver-dependent; unavailable values are shown as unavailable rather than estimated. Hardware polling runs off the API event loop.
