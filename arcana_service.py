"""Local FastAPI bridge between the Tauri UI and Arcana's Python core."""
from __future__ import annotations

import asyncio
import json
import os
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
    "voice_profile": "British Female",
    "voice_style": "Natural",
    "response_style": "Balanced",
    # Keep extra Gemini TTS requests opt-in.
    "voice_enabled": False,
}

store = None
assistant = None
tts = None
settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
chat_lock = threading.Lock()

app = FastAPI(title="Arcana local service", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "tauri://localhost",
        "http://tauri.localhost",
        "http://localhost:1420",
        "http://127.0.0.1:1420",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["content-type"],
)


class ChatRequest(BaseModel):
    text: str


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
            return {**DEFAULT_SETTINGS, **value}
    except (OSError, ValueError):
        pass
    return dict(DEFAULT_SETTINGS)


def _save_settings() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")


@app.on_event("startup")
async def startup() -> None:
    global store, assistant, tts, settings

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # Development reads the project .env; installed builds read the per-user
    # application-data .env. Existing process environment values take priority.
    env_files = [Path.cwd() / ".env"]
    if getattr(sys, "frozen", False):
        executable_dir = Path(sys.executable).resolve().parent
        env_files.extend([
            executable_dir / ".env",
            executable_dir.parent / ".env",
            executable_dir.parent.parent / ".env",
        ])
    else:
        env_files.append(ROOT / ".env")
    env_files.append(DATA_DIR / ".env")
    for env_file in env_files:
        load_dotenv(env_file, override=False)
    settings = _read_settings()

    from memory.store import MemoryStore

    store = MemoryStore(str(DATABASE_FILE))
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        from brain.assistant import Jarvis
        from providers.gemini import GeminiProvider
        from providers.gemini_tts import GeminiTTS

        provider = GeminiProvider(api_key)
        provider.response_style = str(settings.get("response_style", "Balanced"))
        assistant = Jarvis(provider, store)
        tts = GeminiTTS(provider.client)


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


@app.get("/messages")
async def messages() -> list[dict[str, str]]:
    if store is None:
        return []
    rows = await asyncio.to_thread(store.recent_history, 60)
    return [{"role": role, "text": text} for role, text in rows]


@app.post("/chat")
async def chat(request: ChatRequest) -> dict[str, Any]:
    if assistant is None:
        raise HTTPException(status_code=503, detail="Gemini is not configured. Add GEMINI_API_KEY and restart Arcana.")
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    def respond() -> tuple[str, bool]:
        with chat_lock:
            return assistant.respond(text)

    reply, should_exit = await asyncio.to_thread(respond)
    if settings.get("voice_enabled") and tts is not None and reply:
        profile = str(settings.get("voice_profile", "British Female"))
        style = str(settings.get("voice_style", "Natural"))
        threading.Thread(target=tts.speak, args=(reply, profile, style), daemon=True).start()
    return {"reply": reply, "should_exit": should_exit}


@app.post("/listen")
async def listen() -> dict[str, str]:
    try:
        from providers.voice import listen_once

        text = await asyncio.to_thread(listen_once)
        return {"text": text}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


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
    if accent is not None and (not isinstance(accent, str) or len(accent) not in (7, 9) or not accent.startswith("#")):
        raise HTTPException(status_code=400, detail="Accent must be a hexadecimal color.")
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
