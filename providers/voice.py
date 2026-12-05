"""Windows built-in speech recognition and text-to-speech helpers for JARVIS."""
from __future__ import annotations

import base64
import subprocess


def _run_powershell(script: str, timeout: int = 40) -> str:
    encoding = "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding; $OutputEncoding = [Console]::OutputEncoding; "
    result = subprocess.run(
        ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", encoding + script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        details = (result.stderr or result.stdout or "Windows speech service returned an error.").strip()
        raise RuntimeError(details[-1200:])
    return result.stdout.strip()


def listen_once() -> str:
    """Listen for one phrase with the Windows default microphone and recognizer."""
    script = r"""
Add-Type -AssemblyName System.Speech
$recognizer = New-Object System.Speech.Recognition.SpeechRecognitionEngine
try {
    $recognizer.SetInputToDefaultAudioDevice()
    $recognizer.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $recognizer.InitialSilenceTimeout = [TimeSpan]::FromSeconds(8)
    $recognizer.BabbleTimeout = [TimeSpan]::FromSeconds(5)
    $recognizer.EndSilenceTimeout = [TimeSpan]::FromSeconds(1.2)
    $result = $recognizer.Recognize([TimeSpan]::FromSeconds(30))
    if ($null -eq $result -or [string]::IsNullOrWhiteSpace($result.Text)) { exit 3 }
    [Console]::WriteLine($result.Text)
}
finally {
    $recognizer.Dispose()
}
"""
    try:
        return _run_powershell(script, timeout=40)
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 3:
            raise RuntimeError("I didn't hear a phrase. Press Listen and try again.") from None
        raise


def speak(text: str) -> None:
    """Speak a response aloud using the default installed Windows voice."""
    if not text.strip():
        return
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "try { "
        "$speaker.Volume = 100; $speaker.Rate = 0; "
        f"$message = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded}')); "
        "$speaker.Speak($message) "
        "} finally { $speaker.Dispose() }"
    )
    _run_powershell(script, timeout=max(40, len(text) // 8))
