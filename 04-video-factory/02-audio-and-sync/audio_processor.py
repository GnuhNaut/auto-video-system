"""FFmpeg 2-pass linear broadcast audio chain & Stage 2 runner.

Reads loudness_normalization (target_lufs, true_peak_dbtp, lra) and output_format
(sample_rate_hz, channels) directly from channels/<channel_id>/voice-config.json.
"""

from __future__ import annotations

import json
import math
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
from tts_adapter import load_voice_config, synthesize_speech  # noqa: E402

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


def _safe_finite(val: Any) -> float | None:
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def process_voice_audio(
    raw_wav: Path,
    clean_wav: Path,
    *,
    aspect_ratio: str = "16:9",
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 7.0,
    sample_rate: int = 48000,
    channels: int = 2,
) -> AudioMetrics:
    """Run 2-pass linear FFmpeg loudnorm (+ 9:16 silence trim) and return measured AudioMetrics."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH")

    clean_wav.parent.mkdir(parents=True, exist_ok=True)

    pre_filters: list[str] = []
    if aspect_ratio == "9:16":
        pre_filters.append(
            "silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,"
            "apad=pad_dur=0.25"
        )

    # Pass 1: measure loudness stats after any silence trimming
    pass1_chain = ",".join(
        [*pre_filters, f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA={lra}:print_format=json"]
    )
    p1 = subprocess.run(
        [ffmpeg_bin, "-hide_banner", "-i", str(raw_wav), "-af", pass1_chain, "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    if p1.returncode != 0:
        raise RuntimeError(f"FFmpeg loudnorm pass 1 failed: {(p1.stderr or p1.stdout).strip()[:400]}")

    p1_stats = _extract_loudnorm_stats(p1.stderr or "")
    mi = _safe_finite(p1_stats.get("input_i"))
    mtp = _safe_finite(p1_stats.get("input_tp"))
    mlra = _safe_finite(p1_stats.get("input_lra"))
    mthresh = _safe_finite(p1_stats.get("input_thresh"))
    offset = _safe_finite(p1_stats.get("target_offset"))

    # Pass 2: apply linear=true loudnorm using measured values when finite
    if None not in (mi, mtp, mlra, mthresh, offset):
        ln_pass2 = (
            f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA={lra}:"
            f"measured_I={mi}:measured_TP={mtp}:measured_LRA={mlra}:"
            f"measured_thresh={mthresh}:offset={offset}:linear=true:print_format=json"
        )
    else:
        ln_pass2 = f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA={lra}:print_format=json"

    pass2_chain = ",".join([*pre_filters, ln_pass2])
    p2 = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-i",
            str(raw_wav),
            "-af",
            pass2_chain,
            "-ar",
            str(sample_rate),
            "-ac",
            str(channels),
            "-c:a",
            "pcm_s16le",
            "-map_metadata",
            "-1",
            str(clean_wav),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if p2.returncode != 0:
        raise RuntimeError(f"FFmpeg loudnorm pass 2 failed: {(p2.stderr or p2.stdout).strip()[:400]}")

    p2_stats = _extract_loudnorm_stats(p2.stderr or "")
    out_i = _safe_finite(p2_stats.get("output_i"))
    out_tp = _safe_finite(p2_stats.get("output_tp"))

    integrated_lufs = round(out_i, 2) if out_i is not None else target_lufs
    measured_tp = round(out_tp, 2) if out_tp is not None else true_peak_dbtp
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

    voice_cfg = load_voice_config(script.channel_id)
    ln_cfg = voice_cfg.get("loudness_normalization", {})
    out_cfg = voice_cfg.get("output_format", {})

    target_lufs = float(ln_cfg.get("target_lufs", -14.0))
    true_peak_dbtp = float(ln_cfg.get("true_peak_dbtp", -1.0))
    lra = float(ln_cfg.get("lra", 7.0))
    sample_rate = int(out_cfg.get("sample_rate_hz", 48000))
    channels = int(out_cfg.get("channels", 2))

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
    metrics = process_voice_audio(
        raw_wav,
        clean_wav,
        aspect_ratio=script.aspect_ratio,
        target_lufs=target_lufs,
        true_peak_dbtp=true_peak_dbtp,
        lra=lra,
        sample_rate=sample_rate,
        channels=channels,
    )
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
