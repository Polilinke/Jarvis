"""Local HTTP bridge used by the Arcana Tauri desktop interface."""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from providers.gemini_tts import GeminiTTS, VOICE_PROFILES, VOICE_STYLES
from providers.voice import listen_once, speak
import uvicorn

from brain.assistant import Jarvis
from memory.store import MemoryStore
from providers.gemini import GeminiProvider

load_dotenv()
app = FastAPI(title="Arcana local assistant")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "tauri://localhost", "https://tauri.localhost"],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["content-type"],
)

_api_key = os.getenv("GEMINI_API_KEY")
_assistant: Jarvis | None = None
_store: MemoryStore | None = None
_lock = threading.Lock()
_settings_path = Path("data/arcana_settings.json")
_settings: dict[str, Any] = {}

def initialize() -> None:
    global _assistant, _store
    if _assistant is not None:
        return
    if not _api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to .env.")
    _store = MemoryStore("data/jarvis.db")
    _assistant = Jarvis(GeminiProvider(_api_key), _store)
    global _settings
    try:
        _settings = json.loads(_settings_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _settings = {}

class ChatInput(BaseModel):
    text: str = Field(min_length=1, max_length=8000)

@app.get("/health")
def health() -> dict[str, Any]:
    try:
        initialize()
    except Exception as exc:
        return {"ready": False, "message": str(exc)}
    return {"ready": True, "message": "Arcana is ready"}

@app.get("/messages")
def messages() -> list[dict[str, str]]:
    initialize()
    assert _store is not None
    return [{"role": role, "text": text} for role, text in _store.recent_history(limit=100)]

@app.post("/chat")
def chat(body: ChatInput) -> dict[str, str]:
    initialize()
    assert _assistant is not None
    with _lock:
        reply, should_exit = _assistant.respond(body.text.strip())
    return {"reply": reply, "should_exit": str(should_exit).lower()}

@app.get("/memories")
def memories(query: str = "") -> list[dict[str, Any]]:
    initialize()
    assert _store is not None
    return [{"id": item.id, "text": item.content} for item in _store.search_memories(query, limit=100)]

@app.delete("/memories/{memory_id}")
def forget(memory_id: int) -> dict[str, bool]:
    initialize()
    assert _store is not None
    return {"deleted": _store.forget(memory_id)}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")

class SettingsInput(BaseModel):
    accent: str = "#b49aff"
    voice_profile: str = "British Female"
    voice_style: str = "Natural"
    response_style: str = "Balanced"
    voice_enabled: bool = True

@app.get("/settings")
def get_settings() -> dict[str, Any]:
    initialize()
    return {**{"accent":"#b49aff","voice_profile":"British Female","voice_style":"Natural","response_style":"Balanced","voice_enabled":True}, **_settings}

@app.post("/settings")
def save_settings(body: SettingsInput) -> dict[str, Any]:
    global _settings
    initialize()
    if body.voice_profile not in VOICE_PROFILES or body.voice_style not in VOICE_STYLES:
        raise HTTPException(status_code=400, detail="Choose a supported voice and style.")
    if not body.accent.startswith("#") or len(body.accent) not in (7, 9):
        raise HTTPException(status_code=400, detail="Accent must be a hex color.")
    _settings = body.model_dump()
    _settings_path.parent.mkdir(parents=True, exist_ok=True)
    _settings_path.write_text(json.dumps(_settings, indent=2), encoding="utf-8")
    assert _assistant is not None
    _assistant.provider.response_style = body.response_style
    return _settings

@app.post("/listen")
def listen() -> dict[str, str]:
    try:
        text = listen_once()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not text:
        raise HTTPException(status_code=422, detail="I didn't catch that. Try again.")
    return {"text": text}

@app.post("/speak")
def speak_reply(body: ChatInput) -> dict[str, bool]:
    initialize()
    profile = _settings.get("voice_profile", "British Female")
    style = _settings.get("voice_style", "Natural")
    try:
        assert _assistant is not None
        GeminiTTS(_assistant.provider.client).speak(body.text, profile, style)
    except Exception:
        speak(body.text)
    return {"spoken": True}
