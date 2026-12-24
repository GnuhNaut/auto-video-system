"""Unified TTS Adapter for VieNeu-TTS (vi) and Kokoro (en).

Reads `01-skills-and-governance/channels/<channel_id>/voice-config.json` (fallback to `_template`).
Supports modes: `api`, `cli`, `python`, and `mock` (stdlib WAV synthesis for tests).
"""

from __future__ import annotations

import json
import math
import os
import shlex
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import httpx

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from engine_discovery import get_env  # noqa: E402


def load_voice_config(channel_id: str, project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    channels_dir = project_root / "01-skills-and-governance" / "channels"
    candidate = channels_dir / channel_id / "voice-config.json"
    if not candidate.is_file():
        candidate = channels_dir / "_template" / "voice-config.json"
    return json.loads(candidate.read_text(encoding="utf-8"))


def select_engine_for_language(language: str, voice_cfg: dict[str, Any]) -> str:
    lang = language.split("-")[0].lower()
    mapping = voice_cfg.get("engine_by_language", {})
    if lang in mapping:
        return str(mapping[lang])
    return "vieneu-tts" if lang == "vi" else "kokoro"


def synthesize_mock_wav(text: str, output_wav: Path, sample_rate: int = 48000) -> Path:
    """Synthesize a clean 48kHz stereo WAV with leading/trailing silence + spoken tone envelope."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    word_count = max(3, len(text.split()))
    speech_sec = min(15.0, max(1.2, word_count * 0.25))
    pad_sec = 0.25  # Leading & trailing silence so FFmpeg silenceremove can be verified for real
    total_samples = int((speech_sec + 2 * pad_sec) * sample_rate)
    pad_samples = int(pad_sec * sample_rate)

    frames = bytearray()
    freq = 220.0
    amp = int(32767 * 0.25)
    for i in range(total_samples):
        if i < pad_samples or i >= total_samples - pad_samples:
            val = 0
        else:
            t = (i - pad_samples) / sample_rate
            # Gentle syllable modulation so it looks like voiced audio
            env = 0.6 + 0.4 * abs(math.sin(2.0 * math.pi * 3.0 * t))
            val = int(amp * env * math.sin(2.0 * math.pi * freq * t))
        packed = struct.pack("<hh", val, val)
        frames.extend(packed)

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return output_wav


def synthesize_speech(
    text: str,
    output_wav: Path,
    *,
    channel_id: str,
    language: str,
    mode_override: str | None = None,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Synthesize voiceover WAV using the configured engine and mode."""
    voice_cfg = load_voice_config(channel_id, project_root=project_root)
    engine = select_engine_for_language(language, voice_cfg)
    voice_id = str(voice_cfg.get("voice_id") or "default_narrator")
    speaking_rate = float(voice_cfg.get("speaking_rate") or 1.0)

    if engine == "vieneu-tts":
        mode = mode_override or get_env("VIENEU_TTS_MODE", "api", project_root)
        api_url = get_env("VIENEU_TTS_URL", "http://127.0.0.1:8010/tts", project_root)
        cli_cmd = get_env("VIENEU_TTS_CMD", "", project_root)
    else:
        mode = mode_override or get_env("KOKORO_TTS_MODE", "api", project_root)
        api_url = get_env("KOKORO_TTS_URL", "http://127.0.0.1:8020/tts", project_root)
        cli_cmd = get_env("KOKORO_TTS_CMD", "", project_root)

    output_wav.parent.mkdir(parents=True, exist_ok=True)

    if mode == "mock":
        synthesize_mock_wav(text, output_wav)
    elif mode == "api":
        resp = httpx.post(
            api_url,
            json={"text": text, "voice": voice_id, "speed": speaking_rate, "language": language},
            timeout=120.0,
        )
        resp.raise_for_status()
        output_wav.write_bytes(resp.content)
    elif mode == "cli":
        if not cli_cmd:
            raise RuntimeError(f"CLI command not configured for {engine} in .env")
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".txt",
            encoding="utf-8",
            delete=False,
        ) as tf:
            tf.write(text)
            text_file_path = Path(tf.name)
        try:
            formatted = cli_cmd.format(
                text_file=str(text_file_path),
                text=str(text_file_path),
                out=str(output_wav),
                voice=voice_id,
                rate=speaking_rate,
            )
            raw_args = shlex.split(formatted, posix=(os.name != "nt"))
            args = [
                tok[1:-1] if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ('"', "'") else tok
                for tok in raw_args
            ]
            proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
            if proc.returncode != 0:
                raise RuntimeError(f"TTS CLI failed (rc={proc.returncode}): {(proc.stderr or proc.stdout).strip()}")
        finally:
            text_file_path.unlink(missing_ok=True)
    elif mode == "python":
        raise NotImplementedError(
            f"Direct Python import mode for '{engine}' requires the local package to be installed; "
            "use 'api', 'cli', or 'mock' mode."
        )
    else:
        raise ValueError(f"Unsupported TTS mode: {mode}")

    return {
        "engine": engine,
        "mode": mode,
        "voice_id": voice_id,
        "speaking_rate": speaking_rate,
        "output_wav": str(output_wav),
    }
