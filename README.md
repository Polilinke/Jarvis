# JARVIS

A Gemini-powered terminal assistant with local, persistent memory.

## Start

1. Create a virtual environment: `python -m venv venv`
2. Install dependencies: `venv\\Scripts\\python.exe -m pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your Gemini API key.
4. Run `venv\\Scripts\\python.exe main.py` from this folder.

## Desktop app

Run `venv\\Scripts\\python.exe desktop.py` from this folder to open the native
desktop chat window. It uses the same local memory database as the terminal app.

Click **LISTEN** and speak one command or question; JARVIS transcribes it into
the chat and sends it. Click **VOICE ON** to mute or unmute spoken replies.
Voice input uses the default Windows microphone and an offline English speech
model. Microphone access must be enabled in Windows. The first use downloads
the speech model (about 36 MB) into `data/`.

Conversation history and long-term notes are stored locally in `data/jarvis.db`.
Use `/help` in the app for memory controls. `/clear` only removes conversation
context; use `/forget <number>` to delete a saved long-term note.

## Privacy

JARVIS stores its database locally. When you send a message, it sends your text,
recent conversation history, and relevant saved memories to Gemini to generate
replies. Voice input is only captured after you press **LISTEN**. Audio is transcribed
on your computer with Vosk and only the recognized text is sent to Gemini like
a typed message. Spoken replies use the default Windows text-to-speech voice.
