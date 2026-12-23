"""Auto-discovery and version check for local audio engines (VieNeu-TTS, Kokoro, Whisper)."""

from __future__ import annotations

import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


@dataclass
class EngineStatus:
    name: str
    env_mode: str
    env_target: str
    installed_pkg: str | None
    installed_version: str | None
    cli_path: str | None
    available: bool
    note: str


def read_dotenv(root: Path = PROJECT_ROOT) -> dict[str, str]:
    env_file = root / ".env"
    values: dict[str, str] = {}
    if not env_file.is_file():
        return values
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def get_env(key: str, default: str = "", root: Path = PROJECT_ROOT) -> str:
    val = os.environ.get(key)
    if val is not None and val.strip():
        return val.strip()
    return read_dotenv(root).get(key, default).strip()


def _detect_python_pkg(candidates: list[str]) -> tuple[str | None, str | None]:
    for pkg in candidates:
        try:
            ver = importlib.metadata.version(pkg)
            return pkg, ver
        except importlib.metadata.PackageNotFoundError:
            continue
    return None, None


def fetch_pypi_latest_version(package_name: str, timeout: int = 5) -> str | None:
    try:
        url = f"https://pypi.org/pypi/{package_name}/json"
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data.get("info", {}).get("version") or "")
    except Exception:
        return None


def discover_audio_engines(root: Path = PROJECT_ROOT) -> list[EngineStatus]:
    results: list[EngineStatus] = []

    # 1. VieNeu-TTS (Vietnamese)
    vn_mode = get_env("VIENEU_TTS_MODE", "api", root)
    vn_target = get_env("VIENEU_TTS_URL", "", root) or get_env("VIENEU_TTS_CMD", "", root)
    vn_pkg, vn_ver = _detect_python_pkg(["vieneu-tts", "vieneu_tts", "vieneu"])
    vn_cli = shutil.which("vieneu-tts") or shutil.which("vieneu")
    vn_avail = bool(vn_pkg or vn_cli or vn_target)
    vn_note = (
        f"Configured via .env ({vn_mode}: {vn_target})"
        if vn_target
        else (f"Python pkg {vn_pkg}=={vn_ver}" if vn_pkg else ("CLI in PATH" if vn_cli else "Not detected; set VIENEU_TTS_URL or VIENEU_TTS_CMD in .env"))
    )
    results.append(EngineStatus("VieNeu-TTS", vn_mode, vn_target, vn_pkg, vn_ver, vn_cli, vn_avail, vn_note))

    # 2. Kokoro TTS (English)
    ko_mode = get_env("KOKORO_TTS_MODE", "api", root)
    ko_target = get_env("KOKORO_TTS_URL", "", root) or get_env("KOKORO_TTS_CMD", "", root)
    ko_pkg, ko_ver = _detect_python_pkg(["kokoro", "kokoro-onnx", "kokoro_onnx"])
    ko_cli = shutil.which("kokoro") or shutil.which("kokoro-tts")
    ko_avail = bool(ko_pkg or ko_cli or ko_target)
    ko_note = (
        f"Configured via .env ({ko_mode}: {ko_target})"
        if ko_target
        else (f"Python pkg {ko_pkg}=={ko_ver}" if ko_pkg else ("CLI in PATH" if ko_cli else "Not detected; set KOKORO_TTS_URL or KOKORO_TTS_CMD in .env"))
    )
    results.append(EngineStatus("Kokoro", ko_mode, ko_target, ko_pkg, ko_ver, ko_cli, ko_avail, ko_note))

    # 3. WhisperX / faster-whisper
    wh_mode = get_env("WHISPER_ENGINE", "faster-whisper", root)
    wh_model = get_env("WHISPER_MODEL", "large-v3-turbo", root)
    wh_pkg, wh_ver = _detect_python_pkg(["whisperx", "faster-whisper", "openai-whisper"])
    wh_cli = shutil.which("whisperx") or shutil.which("whisper")
    wh_avail = bool(wh_pkg or wh_cli)
    wh_note = (
        f"Python pkg {wh_pkg}=={wh_ver} (model={wh_model})"
        if wh_pkg
        else (f"CLI at {wh_cli}" if wh_cli else "Not installed in .venv; install whisperx or faster-whisper")
    )
    results.append(EngineStatus("Whisper", wh_mode, wh_model, wh_pkg, wh_ver, wh_cli, wh_avail, wh_note))

    return results


def upgrade_installed_package(pkg_name: str) -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--upgrade", pkg_name],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "").strip() or (proc.stderr or "").strip()
    return proc.returncode == 0, out.splitlines()[-1] if out else ""
