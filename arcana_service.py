"""Local FastAPI bridge between the Tauri UI and Arcana's Python core."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("ARCANA_DATA_DIR", ROOT / "data")).expanduser()
SETTINGS_FILE = DATA_DIR / "arcana_settings.json"
DATABASE_FILE = DATA_DIR / "jarvis.db"

DEFAULT_SETTINGS: dict[str, Any] = {
    "accent": "#b49aff",
    "voice_profile": "British Male",
    "voice_style": "Natural",
    "response_style": "Balanced",
    "voice_enabled": True,
    "schema_version": 2,
}

store = None
assistant = None
settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
chat_lock = threading.Lock()
voice_lock = threading.Lock()

app = FastAPI(title="Arcana local service", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "tauri://localhost", "http://tauri.localhost",
        "http://localhost:1420", "http://127.0.0.1:1420",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS", "DELETE"],
    allow_headers=["content-type"],
)


class ChatRequest(BaseModel):
    text: str
    conversation_id: int | None = None


class ConversationRequest(BaseModel):
    title: str | None = None


class RenameRequest(BaseModel):
    title: str


class SettingsRequest(BaseModel):
    accent: str | None = None
    voice_profile: str | None = None
    voice_style: str | None = None
    response_style: str | None = None
    voice_enabled: bool | None = None


def _read_settings() -> dict[str, Any]:
    try:
        value = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            merged = {**DEFAULT_SETTINGS, **value}
            if "schema_version" not in value:
                # Older builds defaulted spoken replies off and exposed a
                # female-only British profile. Migrate once to voice-enabled
                # local speech with the requested male British profile.
                merged["voice_enabled"] = True
                if merged.get("voice_profile") in ("British Female", "British"):
                    merged["voice_profile"] = "British Male"
            merged["schema_version"] = 2
            return merged
    except (OSError, ValueError):
        pass
    return dict(DEFAULT_SETTINGS)


def _save_settings() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def _installed_voices() -> list[dict[str, str]]:
    if sys.platform != "win32":
        return []
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$v=@($s.GetInstalledVoices() | ForEach-Object { "
        "[PSCustomObject]@{name=$_.VoiceInfo.Name; culture=$_.VoiceInfo.Culture.Name; "
        "gender=$_.VoiceInfo.Gender.ToString()} }); "
        "$s.Dispose(); ConvertTo-Json -InputObject $v -Compress"
    )
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode != 0 or not result.stdout.strip():
            return []
        value = json.loads(result.stdout)
        if isinstance(value, dict):
            value = [value]
        return [
            {"name": str(item.get("name", "")), "culture": str(item.get("culture", "")),
             "gender": str(item.get("gender", ""))}
            for item in value if item.get("name")
        ]
    except Exception:
        return []


def _voice_for_profile(profile: str, voices: list[dict[str, str]] | None = None) -> str:
    voices = voices if voices is not None else _installed_voices()
    if profile == "Russian Male":
        culture, gender = "ru-RU", "Male"
    else:
        culture, gender = "en-GB", "Male"
    selected = next(
        (voice["name"] for voice in voices
         if voice["culture"].lower().startswith(culture.lower())
         and voice["gender"].lower() == gender.lower()),
        None,
    )
    return selected or ""


def _speak_reply(text: str, profile: str, style: str = "Natural") -> None:
    try:
        from providers.voice import speak
        voice_name = _voice_for_profile(profile)
        if not voice_name:
            raise RuntimeError(
                f"No installed {profile} Windows speech voice was found. "
                "Install the matching language and male voice in Windows Settings."
            )
        rate = -1 if style == "Warm & relaxed" else (1 if style == "Bright & expressive" else 0)
        with voice_lock:
            speak(text, voice_name=voice_name, rate=rate)
    except Exception as exc:
        print(f"Arcana speech output failed: {exc}", file=sys.stderr)


@app.on_event("startup")
async def startup() -> None:
    global store, assistant, settings
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # Tauri may launch the frozen sidecar with its working directory set
    # to src-tauri, the install directory, or another runtime folder. Search
    # parent directories as well as the sidecar and app-data directories so
    # a project-root .env is found reliably during development.
    env_files: list[Path] = []
    search_roots = [Path.cwd(), ROOT, Path(sys.executable).resolve().parent]
    for root in search_roots:
        current = root.resolve()
        for _ in range(7):
            candidate = current / ".env"
            if candidate not in env_files:
                env_files.append(candidate)
            if current.parent == current:
                break
            current = current.parent
    env_files.append(DATA_DIR / ".env")
    for env_file in env_files:
        if env_file.is_file():
            load_dotenv(env_file, override=False)
    if not os.getenv("GEMINI_API_KEY", "").strip():
        print(
            "Arcana: GEMINI_API_KEY was not found. Checked .env files beside "
            "the working directory, sidecar, parent folders, and app data.",
            file=sys.stderr,
        )
    settings = _read_settings()

    from memory.store import MemoryStore
    store = MemoryStore(str(DATABASE_FILE))
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        from brain.assistant import Jarvis
        from providers.gemini import GeminiProvider
        provider = GeminiProvider(api_key)
        provider.response_style = str(settings.get("response_style", "Balanced"))
        assistant = Jarvis(provider, store)


@app.on_event("shutdown")
async def shutdown() -> None:
    if store is not None:
        store.close()


@app.get("/health")
async def health() -> dict[str, Any]:
    ready = assistant is not None
    return {
        "ready": ready,
        "message": "Arcana ready" if ready else "Add GEMINI_API_KEY to the Arcana .env file, then restart Arcana",
    }


@app.get("/conversations")
async def conversations() -> list[dict[str, Any]]:
    if store is None:
        return []
    return await asyncio.to_thread(store.list_conversations, 100)


@app.post("/conversations")
async def create_conversation(request: ConversationRequest) -> dict[str, Any]:
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana storage is not ready.")
    conversation_id = await asyncio.to_thread(store.create_conversation, request.title or "New chat")
    return {"id": conversation_id, "title": request.title or "New chat"}


@app.get("/conversations/{conversation_id}/messages")
async def conversation_messages(conversation_id: int) -> list[dict[str, str]]:
    if store is None or not store.conversation_exists(conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    rows = await asyncio.to_thread(store.recent_history, 200, conversation_id)
    return [{"role": role, "text": text} for role, text in rows]


@app.patch("/conversations/{conversation_id}")
async def rename_conversation(conversation_id: int, request: RenameRequest) -> dict[str, bool]:
    if store is None or not await asyncio.to_thread(store.rename_conversation, conversation_id, request.title):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"success": True}


@app.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: int) -> dict[str, bool]:
    if store is None or not await asyncio.to_thread(store.delete_conversation, conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"success": True}


@app.get("/messages")
async def messages(conversation_id: int | None = None) -> list[dict[str, str]]:
    if store is None:
        return []
    rows = await asyncio.to_thread(store.recent_history, 60, conversation_id)
    return [{"role": role, "text": text} for role, text in rows]


@app.post("/chat")
async def chat(request: ChatRequest) -> dict[str, Any]:
    if assistant is None:
        raise HTTPException(status_code=503, detail="Gemini is not configured. Add GEMINI_API_KEY and restart Arcana.")
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    conversation_id = request.conversation_id
    if conversation_id is not None and not await asyncio.to_thread(store.conversation_exists, conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")

    def respond() -> tuple[str, bool]:
        with chat_lock:
            return assistant.respond(text, conversation_id)

    reply, should_exit = await asyncio.to_thread(respond)
    if settings.get("voice_enabled") and reply:
        threading.Thread(
            target=_speak_reply,
            args=(reply, str(settings.get("voice_profile", "British Male")), str(settings.get("voice_style", "Natural"))),
            daemon=True,
        ).start()
    return {"reply": reply, "should_exit": should_exit}


@app.post("/listen")
async def listen() -> dict[str, str]:
    try:
        from providers.voice import listen_once
        text = await asyncio.to_thread(listen_once)
        return {"text": text}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/speak")
async def speak_test() -> dict[str, bool]:
    profile = str(settings.get("voice_profile", "British Male"))
    threading.Thread(
        target=_speak_reply,
        args=(f"Hello. This is Arcana speaking with the {profile} voice profile.", profile, str(settings.get("voice_style", "Natural"))),
        daemon=True,
    ).start()
    return {"success": True}


@app.get("/voices")
async def voices() -> dict[str, Any]:
    installed = await asyncio.to_thread(_installed_voices)
    return {
        "voices": installed,
        "profiles": {
            profile: {
                "available": bool(_voice_for_profile(profile, installed)),
                "voice_name": _voice_for_profile(profile, installed) or None,
            }
            for profile in ("British Male", "Russian Male")
        },
    }


@app.get("/memories")
async def memories() -> list[dict[str, Any]]:
    if store is None:
        return []
    items = await asyncio.to_thread(store.search_memories, "", 30)
    return [{"id": item.id, "text": item.content} for item in items]


@app.get("/settings")
async def get_settings() -> dict[str, Any]:
    return dict(settings)


@app.post("/settings")
async def update_settings(request: SettingsRequest) -> dict[str, Any]:
    global settings
    updates = request.model_dump(exclude_none=True)
    accent = updates.get("accent")
    if accent is not None and (
        not isinstance(accent, str) or len(accent) not in (7, 9)
        or not accent.startswith("#")
    ):
        raise HTTPException(status_code=400, detail="Accent must be a hexadecimal color.")
    if "voice_profile" in updates and updates["voice_profile"] not in ("British Male", "Russian Male"):
        raise HTTPException(status_code=400, detail="Choose British Male or Russian Male.")
    settings.update(updates)
    if assistant is not None and "response_style" in updates:
        assistant.provider.response_style = str(updates["response_style"])
    _save_settings()
    return dict(settings)


def main() -> None:
    import argparse
    import uvicorn
    parser = argparse.ArgumentParser(description="Arcana local desktop service")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
