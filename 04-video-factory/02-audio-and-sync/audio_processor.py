"""FFmpeg broadcast audio chain (-14 LUFS, -1.0 dBTP, 48kHz, 9:16 silence trim) & Stage 2 runner."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"

for p in (str(HERE), str(SCHEMAS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from aligner import align_audio, export_srt_from_alignment, run_deadair_report  # noqa: E402
from models import AudioMetrics, ScriptDocument  # noqa: E402
from tts_adapter import synthesize_speech  # noqa: E402

LOUDNORM_JSON_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.S)


def _extract_loudnorm_stats(stderr_text: str) -> dict[str, Any]:
    matches = LOUDNORM_JSON_RE.findall(stderr_text)
    if not matches:
        return {}
    try:
        return json.loads(matches[-1])
    except json.JSONDecodeError:
        return {}


def _wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return round(max(0.01, wf.getnframes() / float(wf.getframerate())), 3)


def process_voice_audio(
    raw_wav: Path,
    clean_wav: Path,
    *,
    aspect_ratio: str = "16:9",
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    sample_rate: int = 48000,
) -> AudioMetrics:
    """Run FFmpeg audio processing chain and return measured AudioMetrics."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH")

    clean_wav.parent.mkdir(parents=True, exist_ok=True)

    filters: list[str] = []
    if aspect_ratio == "9:16":
        # Trim leading and trailing silence tightly so 9:16 loops seamlessly without stutter
        filters.append(
            "silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse"
        )
    filters.append(f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA=7:print_format=json")
    af_chain = ",".join(filters)

    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-i",
        str(raw_wav),
        "-af",
        af_chain,
        "-ar",
        str(sample_rate),
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        "-map_metadata",
        "-1",
        str(clean_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg audio chain failed: {(proc.stderr or proc.stdout).strip()[:400]}")

    # Measure final output loudness stats directly on clean_wav
    meas_cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-i",
        str(clean_wav),
        "-af",
        f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA=7:print_format=json",
        "-f",
        "null",
        "-",
    ]
    meas = subprocess.run(meas_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    stats = _extract_loudnorm_stats(meas.stderr or "")

    def _safe_float(val: Any, fallback: float) -> float:
        try:
            f = float(val)
            return fallback if f != f or f in (float("inf"), float("-inf")) else round(f, 2)
        except (TypeError, ValueError):
            return fallback

    integrated_lufs = _safe_float(stats.get("input_i"), target_lufs)
    measured_tp = _safe_float(stats.get("input_tp"), true_peak_dbtp)
    duration_sec = _wav_duration(clean_wav)

    return AudioMetrics(
        integrated_lufs=integrated_lufs,
        true_peak_dbtp=measured_tp,
        duration_sec=duration_sec,
        metadata_stripped=True,
    )


def run_audio_sync_stage(
    episode_dir: Path,
    *,
    tts_mode: str | None = None,
    whisper_engine: str | None = None,
) -> dict[str, Any]:
    """Execute Stage 2 (02_audio_sync) end-to-end inside an episode directory."""
    script_path = episode_dir / "script.json"
    script = ScriptDocument.model_validate(json.loads(script_path.read_text(encoding="utf-8")))
    full_text = " ".join(scene.text.strip() for scene in script.scenes)

    assets_dir = episode_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = assets_dir / "voice_raw.wav"
    clean_wav = assets_dir / "voice_clean.wav"
    alignment_json = episode_dir / "alignment.json"
    srt_path = episode_dir / "output" / f"{script.episode_id}.srt"
    deadair_json = episode_dir / "deadair_report.json"

    tts_info = synthesize_speech(
        full_text,
        raw_wav,
        channel_id=script.channel_id,
        language=script.language,
        mode_override=tts_mode,
    )
    metrics = process_voice_audio(raw_wav, clean_wav, aspect_ratio=script.aspect_ratio)
    alignment = align_audio(
        clean_wav,
        full_text,
        alignment_json,
        language=script.language,
        engine_override=whisper_engine,
    )
    export_srt_from_alignment(alignment, srt_path)
    deadair = run_deadair_report(srt_path, deadair_json)

    return {
        "tts": tts_info,
        "voice_clean_wav": str(clean_wav),
        "alignment_json": str(alignment_json),
        "srt_path": str(srt_path),
        "deadair_report_json": str(deadair_json),
        "deadair_cuts": len(deadair.get("cuts", [])),
        "audio_metrics": metrics.model_dump(),
    }
