"""Windows speech output and private, on-device voice recognition for JARVIS."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("ARCANA_DATA_DIR", PROJECT_DIR / "data")).expanduser()
MODEL_NAME = "vosk-model-small-en-in-0.4"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
MODEL_DIR = DATA_DIR / MODEL_NAME
_MODEL = None
_MODEL_LOCK = threading.Lock()


def _load_model():
    global _MODEL
    if _MODEL is not None:
        return _MODEL

    with _MODEL_LOCK:
        if _MODEL is not None:
            return _MODEL
        try:
            from vosk import Model
        except ImportError as exc:
            raise RuntimeError(
                "Voice recognition packages are missing. Reinstall with "
                "python -m pip install -r requirements-tauri.txt (Tauri) or requirements.txt (Qt)."
            ) from exc

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not (MODEL_DIR / "conf").is_dir():
            with tempfile.TemporaryDirectory(prefix="jarvis-vosk-", dir=DATA_DIR) as temp:
                temp_dir = Path(temp)
                archive_path = temp_dir / "model.zip"
                request = urllib.request.Request(MODEL_URL, headers={"User-Agent": "JARVIS/1.0"})
                try:
                    with urllib.request.urlopen(request, timeout=30) as response, archive_path.open("wb") as archive_file:
                        total = 0
                        while True:
                            chunk = response.read(1024 * 1024)
                            if not chunk:
                                break
                            total += len(chunk)
                            if total > 100 * 1024 * 1024:
                                raise RuntimeError("The voice model download was larger than expected.")
                            archive_file.write(chunk)
                except Exception as exc:
                    raise RuntimeError(f"Couldn't download the offline speech model: {exc}") from exc

                staging = temp_dir / "extracted"
                staging.mkdir()
                root = staging.resolve()
                with zipfile.ZipFile(archive_path) as archive:
                    for item in archive.infolist():
                        member = PurePosixPath(item.filename)
                        destination = (staging / Path(*member.parts)).resolve()
                        if member.is_absolute() or ".." in member.parts or not destination.is_relative_to(root):
                            raise RuntimeError("The speech model archive contains an unsafe path.")
                    archive.extractall(staging)

                unpacked = staging / MODEL_NAME
                if not (unpacked / "conf").is_dir():
                    raise RuntimeError("The downloaded speech model is incomplete.")
                if MODEL_DIR.exists():
                    shutil.rmtree(MODEL_DIR)
                shutil.move(str(unpacked), str(MODEL_DIR))

        try:
            _MODEL = Model(str(MODEL_DIR))
        except Exception as exc:
            raise RuntimeError(f"Couldn't load the offline speech model: {exc}") from exc
        return _MODEL


def listen_once() -> str:
    """Listen for one phrase and transcribe it locally with Vosk."""
    try:
        import speech_recognition as sr
        from vosk import KaldiRecognizer
    except ImportError as exc:
        raise RuntimeError(
            "Voice recognition packages are missing. Reinstall with "
            "python -m pip install -r requirements-tauri.txt (Tauri) or requirements.txt (Qt)."
        ) from exc

    model = _load_model()
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone(sample_rate=16000) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(source, timeout=8, phrase_time_limit=25)
    except sr.WaitTimeoutError:
        raise RuntimeError("I didn't hear a phrase. Press Listen and try again.") from None
    except OSError as exc:
        raise RuntimeError(f"Couldn't open the microphone: {exc}") from exc

    decoder = KaldiRecognizer(model, 16000)
    decoder.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
    text = json.loads(decoder.FinalResult()).get("text", "").strip()
    if not text:
        raise RuntimeError("I couldn't make out those words. Please try again.")
    return text



def listen_for_wake_word(stop_event: threading.Event, on_wake) -> None:
    """Listen for Hey Arcana with on-device Vosk transcription."""
    try:
        import speech_recognition as sr
        from vosk import KaldiRecognizer
    except ImportError as exc:
        raise RuntimeError("Voice recognition packages are missing. Reinstall the project requirements.") from exc
    model = _load_model()
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone(sample_rate=16000) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            while not stop_event.is_set():
                try:
                    audio = recognizer.listen(source, timeout=1, phrase_time_limit=4)
                except sr.WaitTimeoutError:
                    continue
                decoder = KaldiRecognizer(model, 16000)
                decoder.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
                phrase = json.loads(decoder.FinalResult()).get("text", "").lower()
                if "hey arcana" in phrase or "hey arcan" in phrase:
                    on_wake()
    except OSError as exc:
        raise RuntimeError(f"Couldn't open the microphone: {exc}") from exc

def speak(text: str, voice_name: str = "", rate: int = 0, volume: int = 100) -> None:
    """Speak a response aloud using the default installed Windows voice."""
    if not text.strip():
        return
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    voice_encoded = base64.b64encode(voice_name.encode("utf-8")).decode("ascii")
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "try { "
        f"$speaker.Volume = {max(0, min(100, int(volume)))}; $speaker.Rate = {max(-10, min(10, int(rate)))}; "
        f"$voice = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{voice_encoded}')); "
        "if ($voice) { try { $speaker.SelectVoice($voice) } catch {} }; "
        f"$message = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded}')); "
        "$speaker.Speak($message) "
        "} finally { $speaker.Dispose() }"
    )
    subprocess.run(
        ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
         "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding; " + script],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=max(40, len(text) // 8),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
