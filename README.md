# Arcana

A Gemini-powered terminal assistant with local, persistent memory.

## Start

1. Create a virtual environment: `python -m venv venv`
2. Install dependencies: `venv\\Scripts\\python.exe -m pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your Gemini API key.
4. Run `venv\\Scripts\\python.exe main.py` from this folder.

## Desktop app

Run `venv\\Scripts\\python.exe desktop.py` from this folder to open the native
desktop chat window. It uses the same local memory database as the terminal app.

Click **LISTEN** for offline push-to-talk transcription; recognized text is
sent as a normal Gemini chat message. Click **VOICE ON** to mute or unmute
Windows spoken replies to typed chat.

Click **LIVE TALK** for a real-time spoken conversation with Gemini 4 Live. The animated voice rings respond separately to microphone input and Arcana’s speech. Use **THEME** at the bottom of the window to choose and save an accent color. **WAKE WORD** is off by default; when enabled, Vosk listens locally for “Hey Arcana” and then starts a one phrase recording. Use the button again to stop standby listening. Arcana asks before opening apps and websites.
While this mode is active, microphone audio streams to Google and spoken replies
play through your default audio output. It uses medium background reasoning.
Click **LIVE STOP** to end the session. The default Windows microphone must be
available. First use of LISTEN downloads an offline English speech model
(about 36 MB) into data/.

Conversation history and long-term notes are stored locally in `data/jarvis.db`.
Use `/help` in the app for memory controls. `/clear` only removes conversation
context; use `/forget <number>` to delete a saved long-term note.

## Account connections\n\nThe **CONNECTIONS** panel opens Google Calendar, Drive, Gmail, and Instagram in your browser. Linking Google data directly inside Arcana still requires a Desktop OAuth client from Google Cloud Console at `data/google_client_secret.json`, plus choosing the services and permissions you want. Do not commit OAuth files or tokens. Meta’s official Instagram API supports Creator and Business accounts; personal-account access is limited to opening Instagram in a browser.\n\n## Privacy

Arcana stores its database locally. Typed chat sends your text, recent
conversation history, and relevant saved memories to Gemini. **LISTEN** captures
audio only after you press it; Vosk transcribes locally and sends only the
recognized text. **WAKE WORD** listens for its phrase on this PC using Vosk; standby audio is not uploaded. **LIVE TALK** streams microphone audio to Google while active
and does not save audio in Arcana. Spoken typed-chat replies use the default
Windows text-to-speech voice.
