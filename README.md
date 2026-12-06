# Arcana

A Gemini-powered voice companion with a Qt Quick desktop interface and local, persistent memory.

## Run on Windows

Use Python 3.11. From the extracted `Jarvis-main` folder (the folder containing `desktop.py` and `requirements.txt`), open Command Prompt and run:

```bat
py -3.11 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a `.env` file in the same folder with your Gemini key:

```text
GEMINI_API_KEY=your_key_here
```

Start Arcana:

```bat
venv\Scripts\python.exe desktop.py
```

The Qt interface adds a larger one-time download during installation. In GitHub Desktop, use **Fetch origin** and **Pull origin** before launching to get the current version. The terminal assistant remains available with `venv\Scripts\python.exe main.py`.

## Desktop features

The always-visible conversation and voice core stay uncluttered. The side buttons open Settings, Tools, Memories, and Connections when needed. The central rings react to microphone input during Live Talk, Arcana's Live voice output, and optional PC speaker level monitoring. Choose an accent color from the header or Settings. In Settings, choose a British female/male or Russian female/male voice and preview it. Spoken chat replies use Gemini's natural TTS; Live Talk uses the closest built-in Live voice.

**LISTEN** transcribes one phrase locally with Vosk, then sends the recognized text to Gemini. **LIVE** streams microphone audio to Gemini while active and plays Gemini's spoken replies. **VOICE ON/OFF** controls spoken replies to typed chat. **Hey Arcana** wake word listening is off by default and runs locally with Vosk when enabled.

The optional PC audio meter only measures speaker level on this PC while enabled. It does not save or upload captured system audio. Windows 11 may provide an Acrylic system backdrop; the glass-card styling remains in the app if that backdrop is unavailable.

Conversation history and long-term notes are stored locally in `data/jarvis.db`. Use `/help`, `/remember`, `/memories`, `/forget`, and `/clear` in chat for memory controls.

## Account connections

The **Connections** drawer can sign in to Google with read-only Calendar, Drive file-name, and optional Gmail header access. Create a Desktop OAuth client, enable the selected Google APIs, and save its JSON as `data/google_client_secret.json`. Arcana stores the OAuth token in ignored local `data/google_token.json`; never share or commit these files. See [Google's desktop OAuth guide](https://developers.google.com/identity/protocols/oauth2/native-app). Instagram opens in your browser; Meta's official API requires a supported Creator or Business account and separate app credentials for account integration.

## Privacy

Typed chat sends your text, recent conversation history, and relevant saved memories to Gemini. When spoken replies are enabled, the reply text is also sent to Gemini TTS to create the selected voice; this uses additional Gemini API quota. **LISTEN** captures audio only after you press it; Vosk transcribes locally and sends only recognized text. **LIVE** sends microphone audio to Google while active and does not save audio in Arcana. **Wake word** listening is local. **PC AUDIO METER** measures local speaker volume only while enabled and never saves or uploads the captured audio. Spoken typed-chat replies use the Windows text-to-speech voice.
