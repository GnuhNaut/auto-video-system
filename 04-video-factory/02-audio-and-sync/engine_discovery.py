"""Auto-discovery, live TCP/HTTP reachability probe, and update helpers for local audio engines."""

from __future__ import annotations

import importlib.metadata
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.parse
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
    status_label: str  # READY | UNREACHABLE | MISSING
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
        val = v.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'") and val.count(val[0]) == 2:
            val = val[1:-1]
        values[k.strip()] = val
    return values


def get_env(key: str, default: str = "", root: Path = PROJECT_ROOT) -> str:
    val = os.environ.get(key)
    if val is not None and val.strip():
        return val.strip()
    return read_dotenv(root).get(key, default).strip()


def probe_http_endpoint(url: str, timeout: float = 1.5) -> bool:
    """Fast TCP socket probe against an HTTP(S) endpoint host:port (timeout 1.5s)."""
    try:
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname
        if not host:
            return False
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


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


def _evaluate_tts_engine(
    name: str,
    mode: str,
    api_url: str,
    cli_cmd: str,
    pkg_candidates: list[str],
    cli_candidates: list[str],
    env_hint: str,
) -> EngineStatus:
    pkg, ver = _detect_python_pkg(pkg_candidates)
    cli_path = next((shutil.which(c) for c in cli_candidates if shutil.which(c)), None)
    target = api_url if mode == "api" else (cli_cmd or "")

    if mode == "api" and api_url:
        if probe_http_endpoint(api_url, timeout=1.5):
            return EngineStatus(name, mode, api_url, pkg, ver, cli_path, True, "READY", f"API reachable ({api_url})")
        return EngineStatus(
            name,
            mode,
            api_url,
            pkg,
            ver,
            cli_path,
            False,
            "UNREACHABLE",
            f"API configured ({api_url}) but unreachable (timeout 1.5s)",
        )
    if mode == "cli" and cli_cmd:
        return EngineStatus(name, mode, cli_cmd, pkg, ver, cli_path, True, "READY", f"CLI configured via .env ({cli_cmd[:40]})")
    if pkg:
        return EngineStatus(name, mode, target, pkg, ver, cli_path, True, "READY", f"Python pkg {pkg}=={ver}")
    if cli_path:
        return EngineStatus(name, mode, target, pkg, ver, cli_path, True, "READY", f"CLI in PATH ({cli_path})")
    return EngineStatus(name, mode, target, pkg, ver, cli_path, False, "MISSING", f"Not detected; set {env_hint} in .env")


def discover_audio_engines(root: Path = PROJECT_ROOT) -> list[EngineStatus]:
    results: list[EngineStatus] = [
        _evaluate_tts_engine(
            "VieNeu-TTS",
            get_env("VIENEU_TTS_MODE", "api", root),
            get_env("VIENEU_TTS_URL", "", root),
            get_env("VIENEU_TTS_CMD", "", root),
            ["vieneu-tts", "vieneu_tts", "vieneu"],
            ["vieneu-tts", "vieneu"],
            "VIENEU_TTS_URL or VIENEU_TTS_CMD",
        ),
        _evaluate_tts_engine(
            "Kokoro",
            get_env("KOKORO_TTS_MODE", "api", root),
            get_env("KOKORO_TTS_URL", "", root),
            get_env("KOKORO_TTS_CMD", "", root),
            ["kokoro", "kokoro-onnx", "kokoro_onnx"],
            ["kokoro", "kokoro-tts"],
            "KOKORO_TTS_URL or KOKORO_TTS_CMD",
        ),
    ]

    wh_mode = get_env("WHISPER_ENGINE", "faster-whisper", root)
    wh_model = get_env("WHISPER_MODEL", "large-v3-turbo", root)
    wh_cmd = get_env("WHISPER_CMD", "", root)
    wh_pkg, wh_ver = _detect_python_pkg(["whisperx", "faster-whisper", "openai-whisper"])
    wh_cli = shutil.which("whisperx") or shutil.which("whisper")

    if wh_mode == "cli" and wh_cmd:
        results.append(EngineStatus("Whisper", wh_mode, wh_cmd, wh_pkg, wh_ver, wh_cli, True, "READY", f"CLI configured ({wh_cmd[:40]})"))
    elif wh_pkg:
        results.append(EngineStatus("Whisper", wh_mode, wh_model, wh_pkg, wh_ver, wh_cli, True, "READY", f"Python pkg {wh_pkg}=={wh_ver} (model={wh_model})"))
    elif wh_cli:
        results.append(EngineStatus("Whisper", wh_mode, wh_model, wh_pkg, wh_ver, wh_cli, True, "READY", f"CLI at {wh_cli}"))
    else:
        results.append(
            EngineStatus(
                "Whisper",
                wh_mode,
                wh_model,
                wh_pkg,
                wh_ver,
                wh_cli,
                False,
                "MISSING",
                "Not installed in .venv; install whisperx/faster-whisper or set WHISPER_CMD",
            )
        )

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
