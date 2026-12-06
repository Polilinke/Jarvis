# Arcana

A Gemini-powered voice companion with a redesigned desktop dashboard and local, persistent memory.

## Start

1. Create a virtual environment: `python -m venv venv`
2. Install dependencies: `venv\\Scripts\\python.exe -m pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your Gemini API key.
4. Run `venv\\Scripts\\python.exe main.py` from this folder.

## Run on Windows after extracting

Open Command Prompt in the extracted `Jarvis-main` folder (the folder that contains `desktop.py` and `requirements.txt`). Then run:

```bat
py -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a `.env` file in that same folder with your Gemini key:

```text
GEMINI_API_KEY=your_key_here
```

Then start Arcana:

```bat
venv\Scripts\python.exe desktop.py
```

You only need to create the virtual environment and install requirements once for that extracted folder. Later launches use the final command.

## Desktop app

Run `venv\\Scripts\\python.exe desktop.py` from this folder to open the native
desktop chat window. It uses the same local memory database as the terminal app.

Click **LISTEN** for offline push-to-talk transcription; recognized text is
sent as a normal Gemini chat message. Click **VOICE ON** to mute or unmute
Windows spoken replies to typed chat.

Click **LIVE** for a real-time spoken conversation with Gemini 4 Live. The central rings respond separately to your microphone, Arcana’s speech, and optional PC speaker audio. Use **COLORS** in the top bar to choose a preset or custom accent. Drag the dotted grip on a dashboard card to move it up or down; use Settings to show or hide the side panels. The app uses a translucent Windows backdrop where supported and a dark glass-style fallback elsewhere. **WAKE WORD** is off by default; when enabled, Vosk listens locally for “Hey Arcana” and then starts a one phrase recording. Use the button again to stop standby listening. Arcana asks before opening apps and websites.
While this mode is active, microphone audio streams to Google and spoken replies
play through your default audio output. It uses medium background reasoning.
Click **LIVE STOP** to end the session. The default Windows microphone must be
available. First use of LISTEN downloads an offline English speech model
(about 36 MB) into data/.

Use **START MONITOR** in the System Audio card to make the third ring react to what your PC is playing. It captures speaker loopback only while enabled, calculates a live level on this PC, and does not save or send the audio. It requires Windows to expose a loopback device.

Conversation history and long-term notes are stored locally in `data/jarvis.db`.
Use `/help` in the app for memory controls. `/clear` only removes conversation
context; use `/forget <number>` to delete a saved long-term note.

## Account connections

The **CONNECTIONS** panel can sign in to Google with read-only access for Calendar, Drive file names, and optionally recent Gmail headers. You must create a Desktop OAuth client, enable the selected Google APIs, and save its JSON as `data/google_client_secret.json`. Arcana stores the OAuth token in ignored local `data/google_token.json`; never share or commit these files. See [Google’s desktop OAuth guide](https://developers.google.com/identity/protocols/oauth2/native-app). The Instagram button opens Instagram in your browser. Meta’s official API supports Creator and Business accounts, not personal-account messaging; Arcana’s Meta sign-in still needs the account type and app credentials.

## Privacy

Arcana stores its database locally. The optional System Audio monitor measures speaker volume locally only while enabled; it never saves or uploads the captured audio. Typed chat sends your text, recent
conversation history, and relevant saved memories to Gemini. **LISTEN** captures
audio only after you press it; Vosk transcribes locally and sends only the
recognized text. **WAKE WORD** listens for its phrase on this PC using Vosk; standby audio is not uploaded. **LIVE TALK** streams microphone audio to Google while active
and does not save audio in Arcana. Spoken typed-chat replies use the default
Windows text-to-speech voice.
