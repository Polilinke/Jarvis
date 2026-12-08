"""Local FastAPI bridge between the Tauri UI and Arcana's Python core."""
from __future__ import annotations

import asyncio
import html
import json
import os
import platform
import re
import shutil
import socket
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import psutil

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from arcana_extras import router as extras_router
from arcana_intelligence import router as intelligence_router, bind_runtime
from arcana_reminders import schedule as schedule_reminder, remove as remove_reminder

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("ARCANA_DATA_DIR", ROOT / "data")).expanduser()
SETTINGS_FILE = DATA_DIR / "arcana_settings.json"
DATABASE_FILE = DATA_DIR / "jarvis.db"

EDGE_TTS_VOICES = {
    "en-GB-RyanNeural": "Ryan · British male",
    "en-GB-ThomasNeural": "Thomas · British male",
    "en-GB-SoniaNeural": "Sonia · British female",
    "en-IN-PrabhatNeural": "Prabhat · Indian male",
    "en-IN-NeerjaNeural": "Neerja · Indian female",
    "en-US-GuyNeural": "Guy · American male",
    "en-US-JennyNeural": "Jenny · American female",
}

DEFAULT_SETTINGS: dict[str, Any] = {
    "accent": "#b49aff",
    "voice_profile": "en-GB-RyanNeural",
    "voice_style": "Natural",
    "response_style": "Balanced",
    "voice_enabled": True,
    "companion_position": "center",
    "schema_version": 3,
}

store = None
assistant = None
settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
environment_status: dict[str, Any] = {"env_file_loaded": False, "env_file_path": None, "gemini_configured": False}
chat_lock = threading.Lock()
voice_lock = threading.Lock()

app = FastAPI(title="Arcana local service", docs_url=None, redoc_url=None)
app.include_router(extras_router)
app.include_router(intelligence_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "tauri://localhost", "http://tauri.localhost",
        "http://localhost:1420", "http://127.0.0.1:1420",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS", "DELETE"],
    allow_headers=["content-type"],
)


class ChatRequest(BaseModel):
    text: str
    conversation_id: int | None = None


class ConversationRequest(BaseModel):
    title: str | None = None


class RenameRequest(BaseModel):
    title: str | None = None
    folder: str | None = None


class TaskCreate(BaseModel):
    title: str
    due_at: str | None = None
    priority: str = "Normal"
    recurrence: str = "None"


class TaskUpdate(BaseModel):
    title: str | None = None
    due_at: str | None = None
    priority: str | None = None
    completed: bool | None = None
    recurrence: str | None = None


class MemoryUpdate(BaseModel):
    content: str


class SettingsRequest(BaseModel):
    accent: str | None = None
    voice_profile: str | None = None
    voice_style: str | None = None
    response_style: str | None = None
    voice_enabled: bool | None = None
    companion_position: str | None = None


class SpeakRequest(BaseModel):
    text: str
    voice_profile: str = "en-GB-RyanNeural"
    voice_style: str = "Natural"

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
            if merged.get("voice_profile") not in EDGE_TTS_VOICES:
                merged["voice_profile"] = DEFAULT_SETTINGS["voice_profile"]
            if merged.get("companion_position") not in ("center", "top-left", "top-right", "bottom-left", "bottom-right"):
                merged["companion_position"] = "center"
            merged["schema_version"] = 3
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
    # Prefer the exact path supplied by Tauri. Fall back to the project root,
    # executable directory and app-data directory for manual/dev launches.
    configured_env_file = os.environ.get("ARCANA_ENV_FILE", "").strip()
    candidates: list[Path] = []
    if configured_env_file:
        candidates.append(Path(configured_env_file).expanduser())

    for root in (ROOT, Path(sys.executable).resolve().parent, Path.cwd(), DATA_DIR):
        current = root.resolve()
        for _ in range(7):
            candidate = current / ".env"
            if candidate not in candidates:
                candidates.append(candidate)
            if current.parent == current:
                break
            current = current.parent

    selected_env = next((candidate.resolve() for candidate in candidates if candidate.is_file()), None)
    environment_status["env_file_loaded"] = selected_env is not None
    environment_status["env_file_path"] = str(selected_env) if selected_env else None
    if selected_env is not None:
        # override=True also replaces an accidentally inherited empty variable.
        load_dotenv(selected_env, override=True)
        print(f"Arcana: loaded environment file: {selected_env}", file=sys.stderr)
    else:
        print(
            "Arcana: no .env file found. Place .env in the project root or "
            "Arcana app-data folder, or set ARCANA_ENV_FILE.",
            file=sys.stderr,
        )

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    environment_status["gemini_configured"] = bool(api_key)
    print(
        "Arcana: Gemini API key detected." if api_key
        else "Arcana: GEMINI_API_KEY is missing; chat will be unavailable.",
        file=sys.stderr,
    )
    settings = _read_settings()

    from memory.store import MemoryStore
    store = MemoryStore(str(DATABASE_FILE))
    with store._lock:
        store.connection.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, due_at TEXT, priority TEXT NOT NULL DEFAULT 'Normal', completed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, recurrence TEXT NOT NULL DEFAULT 'None')")
        task_columns = {row["name"] for row in store.connection.execute("PRAGMA table_info(tasks)")}
        if "recurrence" not in task_columns:
            store.connection.execute("ALTER TABLE tasks ADD COLUMN recurrence TEXT NOT NULL DEFAULT 'None'")
        store.connection.commit()
    if api_key:
        from brain.assistant import Jarvis
        from providers.gemini import GeminiProvider
        provider = GeminiProvider(api_key)
        provider.response_style = str(settings.get("response_style", "Balanced"))
        provider.model_name = str(settings.get("model_name", provider.model_name))
        provider.fallback_models = list(settings.get("fallback_models", []))
        provider.routing_mode = str(settings.get("routing_mode", "auto"))
        assistant = Jarvis(provider, store)
    bind_runtime(assistant, settings, _save_settings)


@app.on_event("shutdown")
async def shutdown() -> None:
    if store is not None:
        store.close()


@app.get("/health")
async def health() -> dict[str, Any]:
    ready = assistant is not None
    return {
        "ready": ready,
        "gemini_configured": bool(environment_status.get("gemini_configured")),
        "env_file_loaded": bool(environment_status.get("env_file_loaded")),
        "message": "Arcana ready" if ready else "Gemini is not configured. Check the local .env file and restart Arcana.",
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
    if store is None or not await asyncio.to_thread(store.conversation_exists, conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if request.title is not None:
        title = request.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="Conversation title cannot be empty.")
        await asyncio.to_thread(store.rename_conversation, conversation_id, title)
    if request.folder is not None:
        folder = request.folder.strip()
        if not folder or len(folder) > 40:
            raise HTTPException(status_code=400, detail="Folder name must contain 1–40 characters.")
        await asyncio.to_thread(store.move_conversation, conversation_id, folder)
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
async def speak_reply(request: SpeakRequest):
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Speech text cannot be empty.")
    if len(text) > 7000:
        raise HTTPException(status_code=413, detail="Speech text is too long.")
    if request.voice_profile not in EDGE_TTS_VOICES:
        raise HTTPException(status_code=400, detail="Choose a supported Arcana voice.")
    try:
        import edge_tts
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Online neural voices are not installed. Rebuild Arcana with the latest requirements.") from exc
    rate = {"Natural": "+0%", "Warm & relaxed": "-8%", "Bright & expressive": "+7%"}.get(request.voice_style, "+0%")
    async def audio_stream():
        communicator = edge_tts.Communicate(text, request.voice_profile, rate=rate)
        async for chunk in communicator.stream():
            if chunk.get("type") == "audio":
                yield chunk["data"]
    return StreamingResponse(audio_stream(), media_type="audio/mpeg", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.get("/voices")
async def voices() -> dict[str, Any]:
    return {
        "engine": "Microsoft Edge neural voices",
        "requires_internet": True,
        "voices": [{"id": voice_id, "name": label} for voice_id, label in EDGE_TTS_VOICES.items()],
    }



@app.get("/tasks")
async def list_tasks() -> list[dict[str, Any]]:
    if store is None:
        return []
    def read() -> list[dict[str, Any]]:
        with store._lock:
            rows = store.connection.execute("SELECT id, title, due_at, priority, completed, created_at, recurrence FROM tasks ORDER BY completed ASC, id DESC").fetchall()
        return [{**dict(row), "completed": bool(row["completed"])} for row in rows]
    return await asyncio.to_thread(read)


@app.post("/tasks")
async def create_task(request: TaskCreate) -> dict[str, Any]:
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana storage is not ready.")
    title = request.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Task title cannot be empty.")
    if request.priority not in ("Low", "Normal", "High"):
        raise HTTPException(status_code=400, detail="Invalid task priority.")
    if request.recurrence not in ("None", "Daily", "Weekly"):
        raise HTTPException(status_code=400, detail="Invalid task recurrence.")
    def write() -> dict[str, Any]:
        with store._lock:
            cursor = store.connection.execute("INSERT INTO tasks(title, due_at, priority, recurrence) VALUES (?, ?, ?, ?)", (title[:240], request.due_at, request.priority, request.recurrence))
            store.connection.commit()
            row = store.connection.execute("SELECT id, title, due_at, priority, completed, created_at, recurrence FROM tasks WHERE id=?", (cursor.lastrowid,)).fetchone()
        return {**dict(row), "completed": bool(row["completed"])}
    result = await asyncio.to_thread(write)
    await asyncio.to_thread(schedule_reminder, result["id"], result["title"], result["due_at"], result["recurrence"], DATA_DIR)
    return result


@app.patch("/tasks/{task_id}")
async def update_task(task_id: int, request: TaskUpdate) -> dict[str, bool]:
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana storage is not ready.")
    updates = request.model_dump(exclude_unset=True)
    if not updates:
        return {"success": True}
    if "priority" in updates and updates["priority"] not in ("Low", "Normal", "High"):
        raise HTTPException(status_code=400, detail="Invalid task priority.")
    if "recurrence" in updates and updates["recurrence"] not in ("None", "Daily", "Weekly"):
        raise HTTPException(status_code=400, detail="Invalid task recurrence.")
    if "title" in updates:
        updates["title"] = str(updates["title"] or "").strip()[:240]
        if not updates["title"]:
            raise HTTPException(status_code=400, detail="Task title cannot be empty.")
    if not set(updates).issubset({"title", "due_at", "priority", "completed", "recurrence"}):
        raise HTTPException(status_code=400, detail="Invalid task fields.")
    def write() -> bool:
        with store._lock:
            assignments = ", ".join(key + "=?" for key in updates)
            values = [int(value) if key == "completed" else value for key, value in updates.items()]
            cursor = store.connection.execute("UPDATE tasks SET " + assignments + " WHERE id=?", (*values, task_id))
            store.connection.commit()
        return cursor.rowcount > 0
    if not await asyncio.to_thread(write):
        raise HTTPException(status_code=404, detail="Task not found.")
    with store._lock:
        task = store.connection.execute("SELECT id,title,due_at,recurrence,completed FROM tasks WHERE id=?", (task_id,)).fetchone()
    if task:
        if task["completed"]: await asyncio.to_thread(remove_reminder, task_id)
        else: await asyncio.to_thread(schedule_reminder, task_id, task["title"], task["due_at"], task["recurrence"], DATA_DIR)
    return {"success": True}


@app.delete("/tasks/{task_id}")
async def remove_task(task_id: int) -> dict[str, bool]:
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana storage is not ready.")
    def write() -> bool:
        with store._lock:
            cursor = store.connection.execute("DELETE FROM tasks WHERE id=?", (task_id,))
            store.connection.commit()
        return cursor.rowcount > 0
    removed = await asyncio.to_thread(write)
    if not removed:
        raise HTTPException(status_code=404, detail="Task not found.")
    await asyncio.to_thread(remove_reminder, task_id)
    return {"success": True}


def _fetch_news(category: str = "Top", query: str = "", source: str = "") -> list[dict[str, str]]:
    queries = {"India": "India", "World": "world", "Technology": "technology", "Science": "science", "Business": "business", "Health": "health"}
    params = {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
    search_term = query.strip() or queries.get(category, "")
    if source.strip():
        search_term = (search_term + " " if search_term else "") + "source:" + source.strip()
    if search_term:
        params["q"] = search_term
    url = "https://news.google.com/rss?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": "ArcanaDesktop/0.2"})
    with urllib.request.urlopen(request, timeout=12) as response:
        root = ET.fromstring(response.read(2_000_000))
    items: list[dict[str, str]] = []
    for node in root.findall("./channel/item")[:30]:
        source_node = node.find("source")
        source = source_node.text.strip() if source_node is not None and source_node.text else "Google News"
        description = node.findtext("description", default="")
        summary = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", description))).strip() if description else ""
        items.append({"title": html.unescape(node.findtext("title", default="").strip()), "link": node.findtext("link", default="").strip(), "published": node.findtext("pubDate", default="").strip()[:25], "source": source, "summary": html.unescape(summary)[:320]})
    return items


@app.get("/news")
async def news(category: str = "Top", query: str = "", source: str = "") -> dict[str, Any]:
    if category not in ("Top", "India", "World", "Technology", "Science", "Business", "Health"):
        raise HTTPException(status_code=400, detail="Unsupported news category.")
    if len(query) > 160 or len(source) > 100:
        raise HTTPException(status_code=400, detail="News filter is too long.")
    try:
        return {"items": await asyncio.to_thread(_fetch_news, category, query, source), "source": "Google News RSS", "category": category}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="News feed unavailable: " + str(exc)) from exc


@app.get("/desktop/status")
async def desktop_status() -> dict[str, Any]:
    try:
        memory = psutil.virtual_memory()
        disk = shutil.disk_usage(Path.home().anchor or "/")
        return {"platform": platform.platform(), "hostname": socket.gethostname(), "cpu_percent": psutil.cpu_percent(interval=0.15), "memory_percent": round(memory.percent, 1), "memory_used_gb": round(memory.used / (1024 ** 3), 2), "memory_total_gb": round(memory.total / (1024 ** 3), 2), "disk_free_gb": round(disk.free / (1024 ** 3), 1), "disk_total_gb": round(disk.total / (1024 ** 3), 1)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="System status unavailable: " + str(exc)) from exc

@app.get("/memories")
async def memories() -> list[dict[str, Any]]:
    if store is None:
        return []
    items = await asyncio.to_thread(store.search_memories, "", 30)
    with store._lock:
        rows = store.connection.execute("SELECT id, content, source, created_at FROM memories ORDER BY id DESC LIMIT 100").fetchall()
    return [{"id": row["id"], "text": row["content"], "source": row["source"], "created_at": row["created_at"]} for row in rows]


@app.patch("/memories/{memory_id}")
async def edit_memory(memory_id: int, request: MemoryUpdate) -> dict[str, bool]:
    content = request.content.strip()
    if not content or len(content) > 1000:
        raise HTTPException(status_code=400, detail="Memory must contain 1–1000 characters.")
    if store is None or not await asyncio.to_thread(store.update_memory, memory_id, content):
        raise HTTPException(status_code=404, detail="Memory not found.")
    return {"success": True}


@app.delete("/memories/{memory_id}")
async def delete_memory(memory_id: int) -> dict[str, bool]:
    if store is None or not await asyncio.to_thread(store.forget, memory_id):
        raise HTTPException(status_code=404, detail="Memory not found.")
    return {"success": True}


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
    if "voice_profile" in updates and updates["voice_profile"] not in EDGE_TTS_VOICES:
        raise HTTPException(status_code=400, detail="Choose a supported Arcana neural voice.")
    if "companion_position" in updates and updates["companion_position"] not in ("center", "top-left", "top-right", "bottom-left", "bottom-right"):
        raise HTTPException(status_code=400, detail="Choose a valid companion position.")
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