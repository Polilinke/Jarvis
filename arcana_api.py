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

def initialize() -> None:
    global _assistant, _store
    if _assistant is not None:
        return
    if not _api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to .env.")
    _store = MemoryStore("data/jarvis.db")
    _assistant = Jarvis(GeminiProvider(_api_key), _store)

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
