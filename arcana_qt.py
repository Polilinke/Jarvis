"""Arcana's Qt Quick desktop application."""
from __future__ import annotations

import ctypes
import json
import os
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import psutil
from dotenv import load_dotenv
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtQml import QQmlApplicationEngine

from brain.assistant import Jarvis
from memory.store import MemoryStore
from providers.gemini import GeminiProvider
from providers.live_voice import run_live_session
from providers.voice import listen_for_wake_word, listen_once, speak
from providers.gemini_tts import GeminiTTS, VOICE_PROFILES, VOICE_STYLES

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SETTINGS = DATA / "arcana_settings.json"


class ArcanaBridge(QObject):
    stateChanged = Signal()
    messagesChanged = Signal()
    memoriesChanged = Signal()
    workerEvent = Signal(str, object)

    def __init__(self, assistant: Jarvis, store: MemoryStore):
        super().__init__()
        self.assistant = assistant
        self.store = store
        self.settings = self._read_settings()
        self._accent = self.settings.get("accent", "#a98bff")
        self.assistant.provider.response_style = self.settings.get("response_style", "Balanced")
        self._voice_profile = self.settings.get("voice_profile", "British Female")
        if self._voice_profile not in VOICE_PROFILES:
            self._voice_profile = "British Female"
        self._voice_style = self.settings.get("voice_style", "Natural")
        if self._voice_style not in VOICE_STYLES:
            self._voice_style = "Natural"
        self.tts = GeminiTTS(self.assistant.provider.client)
        self._voice_enabled = bool(self.settings.get("voice_enabled", True))
        self._live_active = False
        self._system_audio_active = False
        self._wake_enabled = bool(self.settings.get("wake_word", False))
        self._busy = False
        self._listening = False
        self._status = "Ready when you are"
        self._panel = ""
        self._mic_level = 0.0
        self._arcana_level = 0.0
        self._system_level = 0.0
        self._cpu = 0
        self._ram = 0
        self._disk = 0
        self._weather = "Tap to check"
        self._weather_detail = ""
        self._glass_enabled = False
        self._messages = []
        self._memories = []
        self._audio_stop = None
        self._live_stop = None
        self._wake_stop = None
        self._reminders = []
        self.workerEvent.connect(self._handle_worker_event)
        for role, text in self.store.recent_history(24):
            self._messages.append({"speaker": "YOU" if role == "user" else "ARCANA", "text": text})
        self._metrics_timer = QTimer(self)
        self._metrics_timer.timeout.connect(self._refresh_metrics)
        self._metrics_timer.start(1600)
        self._reminder_timer = QTimer(self)
        self._reminder_timer.timeout.connect(self._check_reminders)
        self._reminder_timer.start(1000)
        self._refresh_metrics()

    @Property(str, notify=stateChanged)
    def voiceProfile(self):
        return self._voice_profile

    @Property(str, notify=stateChanged)
    def voiceStyle(self):
        return self._voice_style

    @Property(str, notify=stateChanged)
    def responseStyle(self):
        return str(self.settings.get("response_style", "Balanced"))

    def _read_settings(self):
        try:
            value = json.loads(SETTINGS.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_settings(self):
        DATA.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")

    def _add_message(self, speaker, text):
        self._messages = (self._messages + [{"speaker": speaker, "text": str(text)}])[-100:]
        self.messagesChanged.emit()

    @Property("QVariantList", notify=messagesChanged)
    def messages(self):
        return self._messages

    @Property("QVariantList", notify=memoriesChanged)
    def memories(self):
        return self._memories

    @Property(str, notify=stateChanged)
    def accent(self):
        return self._accent

    @Property(bool, notify=stateChanged)
    def voiceEnabled(self):
        return self._voice_enabled

    @Property(bool, notify=stateChanged)
    def liveActive(self):
        return self._live_active

    @Property(bool, notify=stateChanged)
    def systemAudioActive(self):
        return self._system_audio_active

    @Property(bool, notify=stateChanged)
    def wakeEnabled(self):
        return self._wake_enabled

    @Property(bool, notify=stateChanged)
    def busy(self):
        return self._busy

    @Property(bool, notify=stateChanged)
    def listening(self):
        return self._listening

    @Property(float, notify=stateChanged)
    def micLevel(self):
        return self._mic_level

    @Property(float, notify=stateChanged)
    def arcanaLevel(self):
        return self._arcana_level

    @Property(float, notify=stateChanged)
    def systemLevel(self):
        return self._system_level

    @Property(int, notify=stateChanged)
    def cpu(self):
        return self._cpu

    @Property(int, notify=stateChanged)
    def ram(self):
        return self._ram

    @Property(int, notify=stateChanged)
    def disk(self):
        return self._disk

    @Property(str, notify=stateChanged)
    def status(self):
        return self._status

    @Property(str, notify=stateChanged)
    def panel(self):
        return self._panel

    @Property(bool, notify=stateChanged)
    def glassEnabled(self):
        return self._glass_enabled

    @Slot(bool)
    def setGlassEnabled(self, enabled):
        self._glass_enabled = bool(enabled)
        self.stateChanged.emit()

    @Property(str, notify=stateChanged)
    def weather(self):
        return self._weather

    @Property(str, notify=stateChanged)
    def weatherDetail(self):
        return self._weather_detail

    @Slot(str)
    def showPanel(self, name):
        self._panel = name
        if self._panel == "Memories":
            self.loadMemories("")
        self.stateChanged.emit()

    @Slot()
    def closePanel(self):
        self._panel = ""
        self.stateChanged.emit()

    @Slot(str)
    def setAccent(self, color):
        if not color.startswith("#") or len(color) not in (7, 9):
            return
        self._accent = "#" + color[-6:]
        self.settings["accent"] = self._accent
        self._save_settings()
        self.stateChanged.emit()

    @Slot(str)
    def sendMessage(self, text):
        text = text.strip()
        if not text or self._busy or self._live_active:
            return
        self._add_message("YOU", text)
        self._busy = True
        self._status = "Arcana is thinking…"
        self.stateChanged.emit()
        threading.Thread(target=self._chat_worker, args=(text,), daemon=True).start()

    def _chat_worker(self, text):
        try:
            reply, should_exit = self.assistant.respond(text)
            self.workerEvent.emit("chat", (reply, should_exit))
        except Exception as exc:
            self.workerEvent.emit("chat", ("I couldn't reach Gemini. Check your connection and API key, then try again.", False))
            self.workerEvent.emit("system", f"Gemini error: {exc}")

    @Slot()
    def listen(self):
        if self._busy or self._listening or self._live_active:
            return
        self._listening = True
        self._status = "Listening on this device…"
        self.stateChanged.emit()
        threading.Thread(target=self._listen_worker, daemon=True).start()

    def _listen_worker(self):
        try:
            text = listen_once()
            self.workerEvent.emit("heard", (text, None))
        except Exception as exc:
            self.workerEvent.emit("heard", ("", str(exc)))

    @Slot()
    def toggleVoice(self):
        self._voice_enabled = not self._voice_enabled
        self.settings["voice_enabled"] = self._voice_enabled
        self._save_settings()
        self.stateChanged.emit()

    @Slot()
    def toggleLive(self):
        if self._live_active:
            if self._live_stop:
                self._live_stop.set()
            self._status = "Ending live voice…"
            self.stateChanged.emit()
            return
        if self._busy or self._listening:
            self._status = "Finish the current request first"
            self.stateChanged.emit()
            return
        stop = threading.Event()
        self._live_stop = stop
        self._live_active = True
        self._status = "Connecting to Gemini Live…"
        self.stateChanged.emit()
        threading.Thread(target=self._live_worker, args=(stop,), daemon=True).start()

    def _live_worker(self, stop):
        try:
            profile = VOICE_PROFILES.get(self._voice_profile, VOICE_PROFILES["British Female"])
            run_live_session(
                self.assistant.provider.client,
                stop,
                lambda text: self.workerEvent.emit("status", text),
                lambda who, text: self.workerEvent.emit("transcript", (who, text)),
                lambda who, level: self.workerEvent.emit("level", (who, level)),
                voice_name=profile["live_voice"],
                voice_style=profile["live_style"],
            )
            error = None
        except Exception as exc:
            error = str(exc)
        self.workerEvent.emit("live_done", error)

    @Slot()
    def toggleSystemAudio(self):
        if self._system_audio_active:
            if self._audio_stop:
                self._audio_stop.set()
            self._system_audio_active = False
            self._status = "System audio monitor stopping"
            self.stateChanged.emit()
            return
        stop = threading.Event()
        self._audio_stop = stop
        self._system_audio_active = True
        self._system_level = 0.0
        self._status = "System audio level is local only"
        self.stateChanged.emit()
        threading.Thread(target=self._audio_worker, args=(stop,), daemon=True).start()

    def _audio_worker(self, stop):
        try:
            from providers.system_audio import run_system_audio_meter
            run_system_audio_meter(stop, lambda level: self.workerEvent.emit("level", ("SYSTEM", level)))
            error = None
        except Exception as exc:
            error = str(exc)
        self.workerEvent.emit("audio_done", error)

    @Slot()
    def toggleWakeWord(self):
        if self._wake_enabled:
            self._wake_enabled = False
            if self._wake_stop:
                self._wake_stop.set()
            self.settings["wake_word"] = False
            self._save_settings()
            self._status = "Wake word is off"
            self.stateChanged.emit()
            return
        stop = threading.Event()
        self._wake_stop = stop
        self._wake_enabled = True
        self.settings["wake_word"] = True
        self._save_settings()
        self._status = "Listening locally for “Hey Arcana”"
        self.stateChanged.emit()
        threading.Thread(target=self._wake_worker, args=(stop,), daemon=True).start()

    def _wake_worker(self, stop):
        try:
            listen_for_wake_word(stop, lambda: self.workerEvent.emit("wake", None))
            error = None
        except Exception as exc:
            error = str(exc)
        if error and not stop.is_set():
            self.workerEvent.emit("system", f"Wake word: {error}")
            self.workerEvent.emit("wake_failed", error)

    @Slot()
    def startAfterWake(self):
        if self._wake_enabled and not self._busy and not self._live_active:
            self.listen()

    @Slot(str, str, str)
    def saveSettings(self, voice_profile, response_style, voice_style):
        if voice_profile not in VOICE_PROFILES or voice_style not in VOICE_STYLES:
            return
        self._voice_profile = voice_profile
        self._voice_style = voice_style
        self.settings.update({
            "voice_profile": voice_profile,
            "voice_style": voice_style,
            "response_style": response_style,
        })
        self.assistant.provider.response_style = response_style
        self._save_settings()
        self._status = "Voice settings saved"
        self.stateChanged.emit()

    @Slot(str, str)
    def previewVoice(self, voice_profile, voice_style):
        if voice_profile not in VOICE_PROFILES or voice_style not in VOICE_STYLES:
            return
        self._status = "Preparing voice preview…"
        self.stateChanged.emit()
        threading.Thread(
            target=self._tts_worker,
            args=("Hello, I'm Arcana. It's lovely to speak with you.", voice_profile, voice_style),
            daemon=True,
        ).start()

    def _speak_tts_async(self, text):
        threading.Thread(
            target=self._tts_worker,
            args=(text, self._voice_profile, self._voice_style),
            daemon=True,
        ).start()

    def _tts_worker(self, text, voice_profile, voice_style):
        try:
            self.tts.speak(text, voice_profile, voice_style)
            self.workerEvent.emit("tts_done", None)
        except Exception as exc:
            # Keep spoken replies available if Google TTS is temporarily unreachable.
            try:
                speak(
                    text,
                    self.settings.get("voice_name", ""),
                    int(self.settings.get("voice_rate", 0)),
                    int(self.settings.get("voice_volume", 100)),
                )
                self.workerEvent.emit("tts_fallback", str(exc))
            except Exception as fallback_exc:
                self.workerEvent.emit("tts_failed", f"{exc}; Windows voice fallback: {fallback_exc}")

    @Slot(str)
    def loadMemories(self, query):
        try:
            items = self.store.search_memories(query.strip(), limit=30)
            self._memories = [{"id": item.id, "text": item.content} for item in items]
        except Exception as exc:
            self._memories = [{"id": "", "text": str(exc)}]
        self.memoriesChanged.emit()

    @Slot(int)
    def forgetMemory(self, memory_id):
        self.store.forget(int(memory_id))
        self.loadMemories("")

    @Slot("QVariantList")
    def connectGoogle(self, services):
        selected = [str(item) for item in services if str(item) in {"calendar", "drive", "gmail"}]
        if not selected:
            self._add_message("SYSTEM", "Select at least one Google service first.")
            return
        if "gmail" in selected:
            self._add_message("SYSTEM", "Gmail access is metadata only (sender, subject, and date). Continue only if you want that access.")
        self._status = "Opening Google's sign-in flow…"
        self.stateChanged.emit()
        threading.Thread(target=self._google_worker, args=(selected,), daemon=True).start()

    def _google_worker(self, services):
        try:
            from providers.google_services import connect, get_service_data
            credentials = connect(services)
            result = "\n".join(get_service_data(credentials, services)) or "Connected. No items to show yet."
            error = None
        except Exception as exc:
            result, error = "", str(exc)
        self.workerEvent.emit("google_done", (result, error))

    @Slot()
    def openInstagram(self):
        QDesktopServices.openUrl(QUrl("https://www.instagram.com"))

    @Slot(str)
    def addReminder(self, title):
        title = title.strip()
        if not title:
            return
        self._reminders.append({"title": title, "due": time.time() + 300})
        self._add_message("SYSTEM", f"Reminder set for five minutes from now: {title}")
        self._status = "Reminder added"
        self.stateChanged.emit()

    def _check_reminders(self):
        now = time.time()
        due = [item for item in self._reminders if item["due"] <= now]
        self._reminders = [item for item in self._reminders if item["due"] > now]
        for item in due:
            self._add_message("SYSTEM", f"Reminder: {item['title']}")
            if self._voice_enabled:
                threading.Thread(target=speak, args=(item["title"],), daemon=True).start()

    @Slot()
    def refreshWeather(self):
        self._status = "Checking local weather…"
        self.stateChanged.emit()
        threading.Thread(target=self._weather_worker, daemon=True).start()

    def _weather_worker(self):
        try:
            req = urllib.request.Request("https://wttr.in/Bengaluru?format=j1", headers={"User-Agent": "Arcana/1.0"})
            with urllib.request.urlopen(req, timeout=8) as response:
                data = json.loads(response.read(400_000).decode("utf-8"))
            current = data["current_condition"][0]
            desc = (current.get("weatherDesc") or [{}])[0].get("value", "Conditions unavailable")
            weather = f"{desc}  ·  {current.get('temp_C', '?')}°C"
            detail = f"Feels like {current.get('FeelsLikeC', '?')}°C  ·  Humidity {current.get('humidity', '?')}%"
            self.workerEvent.emit("weather", (weather, detail))
        except Exception as exc:
            self.workerEvent.emit("weather", ("Weather unavailable", str(exc)))

    @Slot()
    def refreshMetrics(self):
        self._refresh_metrics()

    def _refresh_metrics(self):
        try:
            self._cpu = int(psutil.cpu_percent(None))
            self._ram = int(psutil.virtual_memory().percent)
            self._disk = int(psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").percent)
            self._mic_level *= 0.78
            self._arcana_level *= 0.78
            self._system_level *= 0.84
            self.stateChanged.emit()
        except Exception:
            pass

    def _handle_worker_event(self, kind, payload):
        if kind == "chat":
            self._busy = False
            reply, should_exit = payload
            self._add_message("ARCANA", reply)
            self._status = "Good to see you" if not should_exit else "Closing Arcana…"
            self.stateChanged.emit()
            if self._voice_enabled and reply:
                self._speak_tts_async(reply)
            if should_exit:
                QTimer.singleShot(150, QApplication.quit)
        elif kind == "tts_done":
            self._status = "Voice ready"
            self.stateChanged.emit()
        elif kind == "tts_fallback":
            self._status = "Google voice unavailable; using Windows voice"
            self._add_message("SYSTEM", "Natural Google voice was unavailable, so Arcana used the Windows voice for this reply.")
            self.stateChanged.emit()
        elif kind == "tts_failed":
            self._status = "Couldn't play voice"
            self._add_message("SYSTEM", f"Couldn't play spoken reply: {payload}")
            self.stateChanged.emit()
        elif kind == "heard":
            self._listening = False
            text, error = payload
            if error:
                self._add_message("SYSTEM", error)
                self._status = "Couldn't hear that"
            elif text:
                self.sendMessage(text)
            self.stateChanged.emit()
        elif kind == "transcript":
            who, text = payload
            self._add_message("YOU" if who == "YOU" else "ARCANA", text)
        elif kind == "level":
            who, level = payload
            level = max(0.0, min(1.0, float(level)))
            if who == "YOU":
                self._mic_level = max(self._mic_level * 0.62, level)
            elif who == "ARCANA":
                self._arcana_level = max(self._arcana_level * 0.62, level)
            else:
                self._system_level = max(self._system_level * 0.72, level)
            self.stateChanged.emit()
        elif kind == "status":
            self._status = str(payload)
            self.stateChanged.emit()
        elif kind == "live_done":
            self._live_active = False
            self._live_stop = None
            self._status = "Live voice ended" if not payload else f"Live voice: {payload}"
            if payload:
                self._add_message("SYSTEM", self._status)
            self.stateChanged.emit()
        elif kind == "audio_done":
            if self._audio_stop and self._audio_stop.is_set():
                self._system_audio_active = False
            elif payload:
                self._system_audio_active = False
                self._add_message("SYSTEM", f"System audio monitor: {payload}")
            self._audio_stop = None
            self.stateChanged.emit()
        elif kind == "wake":
            self._status = "Hey Arcana — listening"
            self.stateChanged.emit()
            QTimer.singleShot(0, self.startAfterWake)
        elif kind == "wake_failed":
            self._wake_enabled = False
            self.settings["wake_word"] = False
            self._save_settings()
            self.stateChanged.emit()
        elif kind == "google_done":
            result, error = payload
            self._status = "Google connection failed" if error else "Google connected"
            self._add_message("SYSTEM", error or result)
            self.stateChanged.emit()
        elif kind == "weather":
            self._weather, self._weather_detail = payload
            self._status = "Weather updated"
            self.stateChanged.emit()
        elif kind == "system":
            self._add_message("SYSTEM", str(payload))
            self.stateChanged.emit()

    @Slot()
    def shutdown(self):
        self._metrics_timer.stop()
        self._reminder_timer.stop()
        for event in (self._audio_stop, self._live_stop, self._wake_stop):
            if event:
                event.set()
        self.store.close()


def enable_windows_acrylic(window):
    if os.name != "nt":
        return False
    try:
        hwnd = int(window.winId())
        setter = ctypes.windll.dwmapi.DwmSetWindowAttribute
        setter.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        setter.restype = ctypes.c_long
        # Dark caption, rounded frame, and Desktop Acrylic on supported Windows 11.
        for attribute, value in ((20, 1), (33, 2), (35, 0x1B1012), (36, 0xFFF3F8)):
            data = ctypes.c_int(value)
            setter(ctypes.c_void_p(hwnd), attribute, ctypes.byref(data), ctypes.sizeof(data))
        backdrop = ctypes.c_int(3)  # DWMSBT_TRANSIENTWINDOW
        result = setter(ctypes.c_void_p(hwnd), 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
        return result == 0
    except (AttributeError, OSError, TypeError, ValueError):
        return False

def main():
    load_dotenv(ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY")
    app = QApplication([])
    app.setApplicationName("Arcana")
    if not key:
        QMessageBox.critical(None, "Arcana", "GEMINI_API_KEY is missing. Add it to your .env file.")
        return 1
    DATA.mkdir(exist_ok=True)
    store = MemoryStore(str(DATA / "jarvis.db"))
    assistant = Jarvis(GeminiProvider(key), store)
    bridge = ArcanaBridge(assistant, store)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("bridge", bridge)
    qml_path = ROOT / "arcana.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not engine.rootObjects():
        store.close()
        return 1
    window = engine.rootObjects()[0]
    QTimer.singleShot(350, lambda: bridge.setGlassEnabled(enable_windows_acrylic(window)))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
