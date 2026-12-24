"""Unified TTS Adapter for VieNeu-TTS (vi) and Kokoro (en).

Reads `01-skills-and-governance/channels/<channel_id>/voice-config.json` (fallback to `_template`)
and optionally `pronunciation-map.json` for channel-specific TTS normalization without altering
the original script or subtitles.
Supports modes: `api`, `cli`, `python`, and `mock` (stdlib WAV synthesis for tests).
"""

from __future__ import annotations

import json
import math
import os
import re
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

_VI_DIGITS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")


def _number_to_vi_words(n: int) -> str:
    """Convert a non-negative integer (0..999) into natural spoken Vietnamese words."""
    if n < 0:
        return f"âm {_number_to_vi_words(-n)}"
    if n < 10:
        return _VI_DIGITS[n]
    if n < 20:
        unit = n % 10
        if unit == 0:
            return "mười"
        if unit == 5:
            return "mười lăm"
        return f"mười {_VI_DIGITS[unit]}"
    if n < 100:
        tens, unit = divmod(n, 10)
        base = f"{_VI_DIGITS[tens]} mươi"
        if unit == 0:
            return base
        if unit == 1:
            return f"{base} mốt"
        if unit == 5:
            return f"{base} lăm"
        return f"{base} {_VI_DIGITS[unit]}"
    if n < 1000:
        hundreds, rem = divmod(n, 100)
        base = f"{_VI_DIGITS[hundreds]} trăm"
        if rem == 0:
            return base
        if rem < 10:
            return f"{base} linh {_VI_DIGITS[rem]}"
        return f"{base} {_number_to_vi_words(rem)}"
    return str(n)


def load_voice_config(channel_id: str, project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    channels_dir = project_root / "01-skills-and-governance" / "channels"
    candidate = channels_dir / channel_id / "voice-config.json"
    if not candidate.is_file():
        candidate = channels_dir / "_template" / "voice-config.json"
    return json.loads(candidate.read_text(encoding="utf-8"))


def load_pronunciation_map(channel_id: str, project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    """Load optional per-channel `pronunciation-map.json` if present."""
    candidate = project_root / "01-skills-and-governance" / "channels" / channel_id / "pronunciation-map.json"
    if not candidate.is_file():
        return {}
    return json.loads(candidate.read_text(encoding="utf-8"))


def normalize_text_for_tts(text: str, pron_map: dict[str, Any] | None = None) -> str:
    """Normalize text exclusively for TTS pronunciation (never mutates script.json or subtitles).

    Supports:
    - Dictionary term replacements from `pronunciation-map.json` (`replacements` dict or flat map)
    - Smart Vietnamese regexes for kickoff times (19h15 -> mười chín giờ mười lăm),
      dates (25/12 -> 25 tháng 12), goal differences (+16 -> dương 16, hiệu số -3 -> hiệu số âm 3),
      and scorelines (4-0 -> bốn không, 5-1 -> năm một, 3-1 -> ba một).
    """
    if not text:
        return text

    result = text
    replacements: dict[str, str] = {}
    smart_rules = True

    if pron_map:
        if isinstance(pron_map.get("replacements"), dict):
            replacements = {str(k): str(v) for k, v in pron_map["replacements"].items()}
            smart_rules = bool(pron_map.get("enable_smart_vi_rules", True))
        else:
            replacements = {
                str(k): str(v)
                for k, v in pron_map.items()
                if isinstance(v, str) and k not in {"schema_version", "channel_id", "description"}
            }

    # 1. Exact/boundary dictionary replacements (longest keys first so multi-word names win)
    for src in sorted(replacements.keys(), key=len, reverse=True):
        dst = replacements[src]
        pattern = re.compile(rf"(?<!\w){re.escape(src)}(?!\w)", re.IGNORECASE | re.UNICODE)
        result = pattern.sub(dst, result)

    if smart_rules:
        # 2. Kickoff time: 19h15 -> mười chín giờ mười lăm
        def _repl_time(match: re.Match[str]) -> str:
            hour = int(match.group(1))
            minute = int(match.group(2))
            if minute == 0:
                return f"{_number_to_vi_words(hour)} giờ"
            return f"{_number_to_vi_words(hour)} giờ {_number_to_vi_words(minute)}"

        result = re.sub(r"(?<!\d)(\d{1,2})h(\d{2})(?!\d)", _repl_time, result, flags=re.IGNORECASE)

        # 3. Season notation: 2026/2027 or 2026/27 -> 2026 2027
        result = re.sub(r"(?<!\d)(\d{4})/(\d{2,4})(?!\d)", r"\1 \2", result)

        # 4. Dates: 25/12/2026 -> 25 tháng 12 năm 2026; 25/12 -> 25 tháng 12
        result = re.sub(
            r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)",
            lambda m: f"{int(m.group(1))} tháng {int(m.group(2))} năm {m.group(3)}",
            result,
        )
        result = re.sub(
            r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)",
            lambda m: f"{int(m.group(1))} tháng {int(m.group(2))}",
            result,
        )

        # 5. Goal differences: +16 -> dương 16; hiệu số -3 -> hiệu số âm 3; (-3) -> (âm 3)
        result = re.sub(r"(?<!\w)\+(\d+)\b", r"dương \1", result)
        result = re.sub(r"(?i)(hiệu số\s*)-(\d+)\b", r"\1âm \2", result)
        result = re.sub(r"\((\s*)-(\d+)\b", r"(\1âm \2", result)

        # 6. Scorelines: 4-0 -> bốn không, 5-1 -> năm một, 3-1 -> ba một
        def _repl_score(match: re.Match[str]) -> str:
            a = int(match.group(1))
            b = int(match.group(2))
            return f"{_number_to_vi_words(a)} {_number_to_vi_words(b)}"

        result = re.sub(r"(?<!\d)(\d{1,2})\s*-\s*(\d{1,2})(?!\d)", _repl_score, result)

    return re.sub(r"\s+", " ", result).strip()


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
    pron_map = load_pronunciation_map(channel_id, project_root=project_root)
    engine = select_engine_for_language(language, voice_cfg)
    voice_id = str(voice_cfg.get("voice_id") or "default_narrator")
    speaking_rate = float(voice_cfg.get("speaking_rate") or 1.0)

    # Apply pronunciation normalization ONLY for TTS synthesis (never alters script/subtitles)
    spoken_text = normalize_text_for_tts(text, pron_map) if (pron_map or engine == "vieneu-tts") else text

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
        synthesize_mock_wav(spoken_text, output_wav)
    elif mode == "api":
        resp = httpx.post(
            api_url,
            json={"text": spoken_text, "voice": voice_id, "speed": speaking_rate, "language": language},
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
            tf.write(spoken_text)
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
        "pronunciation_normalized": bool(pron_map or engine == "vieneu-tts"),
    }
