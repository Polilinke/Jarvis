"""Optional local-only Windows output meter for Arcana's voice rings."""
from __future__ import annotations

import threading


def run_system_audio_meter(stop_event: threading.Event, on_level) -> None:
    """Measure default speaker loopback RMS; never save or transmit audio."""
    try:
        import numpy as np
        import soundcard as sc
    except ImportError as exc:
        raise RuntimeError(
            "System audio meter needs SoundCard. Reinstall Arcana requirements."
        ) from exc

    speaker = sc.default_speaker()
    loopback = sc.get_microphone(speaker.name, include_loopback=True)
    if not loopback.isloopback:
        loopbacks = [mic for mic in sc.all_microphones(include_loopback=True) if mic.isloopback]
        if not loopbacks:
            raise RuntimeError("Windows did not expose a speaker loopback device.")
        loopback = loopbacks[0]

    with loopback.recorder(samplerate=48000, blocksize=960) as recorder:
        while not stop_event.is_set():
            audio = recorder.record(numframes=480)
            if audio.size:
                rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
                level = max(0.0, min(1.0, rms * 6.0))
                on_level(level)
