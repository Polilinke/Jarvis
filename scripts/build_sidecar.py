"""Build Arcana's Python API as the Windows Tauri sidecar executable."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    if sys.platform != "win32":
        print("Arcana v1 currently targets Windows. Build this sidecar on Windows.")
        return 1

    try:
        rust_info = subprocess.check_output(["rustc", "-vV"], text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Rust is required to identify the Tauri target: {exc}")
        return 1

    target = next(
        (line.split(":", 1)[1].strip() for line in rust_info.splitlines() if line.startswith("host:")),
        "",
    )
    if not target.endswith("windows-msvc"):
        print(f"Unsupported Tauri target: {target or 'unknown'}")
        return 1

    try:
        subprocess.run([sys.executable, "-m", "PyInstaller", "--version"], check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        print("PyInstaller is missing. Install requirements-tauri.txt in the active Python environment.")
        return 1

    build_root = ROOT / "build" / "arcana-sidecar"
    dist_dir = build_root / "dist"
    work_dir = build_root / "work"
    spec_dir = build_root / "spec"
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--name", "arcana-service",
        "--distpath", str(dist_dir),
        "--workpath", str(work_dir),
        "--specpath", str(spec_dir),
        "--collect-all", "google.genai",
        "--collect-all", "google.auth",
        "--collect-all", "psutil",
        "--collect-all", "edge_tts",
        "--collect-all", "aiohttp",
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.lifespan.on",
        "--hidden-import", "speech_recognition",
        "--hidden-import", "vosk",
        "--hidden-import", "pyaudio",
        str(ROOT / "arcana_service.py"),
    ]
    subprocess.run(command, cwd=ROOT, check=True)

    source = dist_dir / "arcana-service.exe"
    target_dir = ROOT / "src-tauri" / "binaries"
    target_dir.mkdir(parents=True, exist_ok=True)
    destination = target_dir / f"arcana-service-{target}.exe"
    shutil.copy2(source, destination)
    print(f"Tauri sidecar ready: {destination.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
