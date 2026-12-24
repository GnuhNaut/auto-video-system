"""FFmpeg 2-pass linear broadcast audio chain, per-channel audio-profile.json, sports_pulse BGM & Stage 2 runner.

Reads loudness_normalization & output_format from `voice-config.json` and per-channel timing/BGM
settings (`speech_rate`, `trim_leading_silence_only`, `tail_pad_sec`, `verdict_pause_sec`,
`bgm_mode`, `bgm_base_db`, `enable_sfx`) from `audio-profile.json`.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"

for p in (str(HERE), str(SCHEMAS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from aligner import (  # noqa: E402
    align_audio,
    check_audio_tail_integrity,
    export_srt_from_alignment,
    run_deadair_report,
    tokenize_script_text,
)
from models import AudioMetrics, ScriptDocument  # noqa: E402
from tts_adapter import load_voice_config, synthesize_speech  # noqa: E402

LOUDNORM_JSON_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.S)


def load_audio_profile(channel_id: str, project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    """Load per-channel `audio-profile.json` (fallback to `_template/audio-profile.json`)."""
    channels_dir = project_root / "01-skills-and-governance" / "channels"
    candidate = channels_dir / channel_id / "audio-profile.json"
    if not candidate.is_file():
        candidate = channels_dir / "_template" / "audio-profile.json"
    if candidate.is_file():
        return json.loads(candidate.read_text(encoding="utf-8"))
    return {
        "speech_rate": 1.0,
        "trim_leading_silence_only": True,
        "tail_pad_sec": 0.35,
        "verdict_pause_sec": 0.0,
        "bgm_mode": "ambient",
        "bgm_base_db": -22.0,
        "enable_sfx": True,
    }


def _one_pole_lowpass(signal: np.ndarray, cutoff_hz: float, sample_rate: int) -> np.ndarray:
    """Smooth 1-pole lowpass filter implemented cleanly in numpy (no scipy dependency needed)."""
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / float(sample_rate)
    alpha = dt / (rc + dt)
    out = np.empty_like(signal)
    acc = 0.0
    for i in range(len(signal)):
        acc = acc + alpha * (float(signal[i]) - acc)
        out[i] = acc
    return out


def ensure_sports_pulse_bgm(
    project_root: Path = PROJECT_ROOT,
    *,
    duration_sec: float = 60.0,
    bpm: float = 112.0,
    sample_rate: int = 48000,
    force_regenerate: bool = False,
) -> Path:
    """Synthesize a clean, dark 112-BPM rhythmic sports pulse WAV (60s stereo 48kHz) once and reuse."""
    bgm_path = project_root / "_runtime" / "media-library" / "bgm" / "sports_pulse_dark.wav"
    if bgm_path.is_file() and bgm_path.stat().st_size > 100_000 and not force_regenerate:
        return bgm_path

    bgm_path.parent.mkdir(parents=True, exist_ok=True)
    n_samples = int(round(duration_sec * sample_rate))
    t = np.arange(n_samples, dtype=np.float64) / float(sample_rate)
    beat_sec = 60.0 / bpm
    rng = np.random.default_rng(20261224)

    # 1. Dark sub-bass pulse on every beat (55 Hz A1 with subtle 110 Hz harmonic) + kick transient
    beat_phase = np.mod(t, beat_sec) / beat_sec
    kick_env = np.exp(-beat_phase * 10.5)
    kick_pitch = 52.0 + 48.0 * np.exp(-beat_phase * 28.0)
    kick_phase = np.cumsum(2.0 * math.pi * kick_pitch / sample_rate)
    kick = 0.42 * kick_env * np.sin(kick_phase)

    # 2. Driving eighth-note muted bass pulse (55 Hz & 65.4 Hz alternating every 4 bars)
    bar_idx = np.floor(t / (4.0 * beat_sec)).astype(np.int64)
    root_freqs = np.where((bar_idx % 4) < 2, 55.0, np.where((bar_idx % 4) == 2, 49.0, 61.74))
    eighth_phase = np.mod(t, beat_sec * 0.5) / (beat_sec * 0.5)
    bass_env = np.exp(-eighth_phase * 4.5) * (0.55 + 0.45 * (np.mod(np.floor(t / (beat_sec * 0.5)), 2) == 0))
    bass_phase = np.cumsum(2.0 * math.pi * root_freqs / sample_rate)
    bass = 0.26 * bass_env * (np.sin(bass_phase) + 0.25 * np.sin(2.0 * bass_phase))

    # 3. Soft dark atmospheric tension bed (minor fifth 110 Hz + 164.8 Hz, very gentle)
    pad = 0.08 * (np.sin(2.0 * math.pi * 110.0 * t) + 0.6 * np.sin(2.0 * math.pi * 164.81 * t))

    # 4. Ultra-soft offbeat hi-hat texture filtered through 2.5 kHz low-pass (never harsh/piercing)
    hat_phase = np.mod(t + beat_sec * 0.25, beat_sec * 0.5) / (beat_sec * 0.5)
    hat_env = np.exp(-hat_phase * 24.0)
    raw_noise = rng.standard_normal(n_samples) * hat_env * 0.14
    soft_hat = _one_pole_lowpass(raw_noise, cutoff_hz=2500.0, sample_rate=sample_rate)

    # Gentle stereo width without muddying center voice
    left = kick + bass + pad + soft_hat * 0.9
    right = kick + bass + pad * 0.96 + np.roll(soft_hat, 120) * 0.9

    # Normalize peak cleanly to -3 dBFS (~0.70) and add tiny loop crossfade edges
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    scale = 0.68 / peak
    left *= scale
    right *= scale

    fade = int(sample_rate * 0.04)
    ramp = np.linspace(0.0, 1.0, fade)
    left[:fade] *= ramp
    right[:fade] *= ramp
    left[-fade:] *= ramp[::-1]
    right[-fade:] *= ramp[::-1]

    stereo = np.column_stack((left, right))
    pcm16 = np.clip(stereo * 32767.0, -32767, 32767).astype("<i2")

    with wave.open(str(bgm_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())

    return bgm_path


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


def ensure_verdict_sub_thud(
    project_root: Path = PROJECT_ROOT,
    *,
    duration_sec: float = 0.35,
    freq_hz: float = 58.0,
    sample_rate: int = 48000,
) -> Path:
    """Generate a compact 0.35s 58Hz fast-decay sub-bass thud into `_runtime/media-library/sfx/verdict_sub_thud.wav`."""
    sfx_dir = project_root / "_runtime" / "media-library" / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    out_wav = sfx_dir / "verdict_sub_thud.wav"
    if out_wav.is_file() and out_wav.stat().st_size > 8000:
        return out_wav

    n_samples = int(round(duration_sec * sample_rate))
    t = np.arange(n_samples, dtype=np.float64) / float(sample_rate)
    # 58Hz pure sub-sine with gentle 8ms attack and fast exponential decay (warm, zero click/harshness)
    attack = np.minimum(1.0, t / 0.008)
    decay = np.exp(-t * 11.5)
    # Slight sub pitch settle 62Hz -> 58Hz over first 60ms for broadcast punch
    phase = 2.0 * math.pi * (freq_hz * t + 4.0 * 0.06 * (1.0 - np.exp(-t / 0.06)))
    mono = np.sin(phase) * attack * decay
    # Taper final 15ms to exact zero
    tail_n = max(1, int(0.015 * sample_rate))
    mono[-tail_n:] *= np.linspace(1.0, 0.0, tail_n)

    peak = float(np.max(np.abs(mono))) or 1.0
    mono = (mono / peak) * 0.85
    stereo = np.stack([mono, mono], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767.0, 32767.0).astype("<i2")

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return out_wav


def _mix_verdict_thud_at_time(
    voice_wav: Path,
    thud_wav: Path,
    *,
    start_sec: float,
    gain_db: float = -18.0,
) -> None:
    """Mix a single subtle sub-thud sample-accurately into `voice_wav` at `start_sec` (in-place)."""
    with wave.open(str(voice_wav), "rb") as vf:
        sr = vf.getframerate()
        nch = vf.getnchannels()
        sw = vf.getsampwidth()
        v_raw = vf.readframes(vf.getnframes())
    if sw != 2:
        return
    with wave.open(str(thud_wav), "rb") as tf:
        t_sr = tf.getframerate()
        t_ch = tf.getnchannels()
        t_raw = tf.readframes(tf.getnframes())
    if t_sr != sr:
        return

    voice = np.frombuffer(v_raw, dtype="<i2").astype(np.float64).reshape(-1, nch)
    thud = np.frombuffer(t_raw, dtype="<i2").astype(np.float64).reshape(-1, t_ch)
    if t_ch == 2 and nch == 1:
        thud = thud.mean(axis=1, keepdims=True)
    elif t_ch == 1 and nch == 2:
        thud = np.repeat(thud, 2, axis=1)

    gain = 10.0 ** (gain_db / 20.0)
    start_idx = max(0, min(len(voice) - 1, int(round(start_sec * sr))))
    end_idx = min(len(voice), start_idx + len(thud))
    if end_idx <= start_idx:
        return

    mixed = voice.copy()
    mixed[start_idx:end_idx] += thud[: end_idx - start_idx] * gain
    pcm = np.clip(mixed, -32767.0, 32767.0).astype("<i2")

    with wave.open(str(voice_wav), "wb") as wf:
        wf.setnchannels(nch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _concat_wavs_with_pause(wav_a: Path, wav_b: Path, pause_sec: float, out_wav: Path) -> Path:
    """Concatenate two WAV files cleanly with an exact `pause_sec` digital silence gap via FFmpeg."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH for verdict pause stitching")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-i",
        str(wav_a),
        "-f",
        "lavfi",
        "-t",
        f"{max(0.02, pause_sec):.3f}",
        "-i",
        "anullsrc=r=48000:cl=stereo",
        "-i",
        str(wav_b),
        "-filter_complex",
        "[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];"
        "[2:a]aresample=48000,aformat=channel_layouts=stereo[a2];"
        "[a0][1:a][a2]concat=n=3:v=0:a=1[aout]",
        "-map",
        "[aout]",
        "-c:a",
        "pcm_s16le",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(out_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg verdict pause concat failed: {(proc.stderr or proc.stdout).strip()[:400]}")
    return out_wav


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
    speech_rate: float = 1.0,
    trim_leading_silence_only: bool = True,
    tail_pad_sec: float = 0.35,
) -> AudioMetrics:
    """Run 2-pass linear FFmpeg loudnorm + leading-only silence trim + atempo + clean tail pad."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH")

    clean_wav.parent.mkdir(parents=True, exist_ok=True)

    pre_filters: list[str] = []
    if trim_leading_silence_only:
        # Strictly trim leading silence ONLY (never stop_periods, never reverse-trim tail)
        pre_filters.append("silenceremove=start_periods=1:start_duration=0.05:start_threshold=-42dB")
    elif aspect_ratio == "9:16":
        pre_filters.append("silenceremove=start_periods=1:start_duration=0.05:start_threshold=-42dB")

    rate = float(speech_rate)
    if abs(rate - 1.0) > 1e-3:
        clamped = max(0.5, min(2.0, rate))
        pre_filters.append(f"atempo={clamped:.4f}")

    # Pass 1: measure loudness stats after leading silence trim & tempo adjustment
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

    # Pass 2: linear=true loudnorm followed by clean digital tail pad (`apad=pad_dur=0.35`)
    if None not in (mi, mtp, mlra, mthresh, offset):
        ln_pass2 = (
            f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA={lra}:"
            f"measured_I={mi}:measured_TP={mtp}:measured_LRA={mlra}:"
            f"measured_thresh={mthresh}:offset={offset}:linear=true:print_format=json"
        )
    else:
        ln_pass2 = f"loudnorm=I={target_lufs}:TP={true_peak_dbtp}:LRA={lra}:print_format=json"

    post_filters: list[str] = []
    if tail_pad_sec > 0:
        post_filters.append(f"apad=pad_dur={tail_pad_sec:.2f}")

    pass2_chain = ",".join([*pre_filters, ln_pass2, *post_filters])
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
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Execute Stage 2 (02_audio_sync) end-to-end inside an episode directory."""
    script_path = episode_dir / "script.json"
    script = ScriptDocument.model_validate(json.loads(script_path.read_text(encoding="utf-8")))
    full_text = " ".join(scene.text.strip() for scene in script.scenes)

    voice_cfg = load_voice_config(script.channel_id, project_root=project_root)
    audio_profile = load_audio_profile(script.channel_id, project_root=project_root)
    ln_cfg = voice_cfg.get("loudness_normalization", {})
    out_cfg = voice_cfg.get("output_format", {})

    target_lufs = float(ln_cfg.get("target_lufs", -14.0))
    true_peak_dbtp = float(ln_cfg.get("true_peak_dbtp", -1.0))
    lra = float(ln_cfg.get("lra", 7.0))
    sample_rate = int(out_cfg.get("sample_rate_hz", 48000))
    channels = int(out_cfg.get("channels", 2))

    speech_rate = float(audio_profile.get("speech_rate", 1.0))
    trim_leading_only = bool(audio_profile.get("trim_leading_silence_only", True))
    tail_pad_sec = float(audio_profile.get("tail_pad_sec", 0.35))
    verdict_pause_sec = float(audio_profile.get("verdict_pause_sec", 0.0))

    if str(audio_profile.get("bgm_mode") or "").lower() == "sports_pulse":
        ensure_sports_pulse_bgm(project_root)

    assets_dir = episode_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = assets_dir / "voice_raw.wav"
    clean_wav = assets_dir / "voice_clean.wav"
    alignment_json = episode_dir / "alignment.json"
    srt_path = episode_dir / "output" / f"{script.episode_id}.srt"
    deadair_json = episode_dir / "deadair_report.json"

    # Insert an exact dramatic pause before the first `is_verdict: true` scene when configured
    verdict_idx = next((i for i, sc in enumerate(script.scenes) if sc.is_verdict and i > 0), None)
    if verdict_idx is not None and verdict_pause_sec > 0.01:
        pre_text = " ".join(s.text.strip() for s in script.scenes[:verdict_idx])
        post_text = " ".join(s.text.strip() for s in script.scenes[verdict_idx:])
        with tempfile.TemporaryDirectory() as tmp_d:
            part_a = Path(tmp_d) / "part_a.wav"
            part_b = Path(tmp_d) / "part_b.wav"
            tts_info = synthesize_speech(
                pre_text,
                part_a,
                channel_id=script.channel_id,
                language=script.language,
                mode_override=tts_mode,
                project_root=project_root,
            )
            synthesize_speech(
                post_text,
                part_b,
                channel_id=script.channel_id,
                language=script.language,
                mode_override=tts_mode,
                project_root=project_root,
            )
            _concat_wavs_with_pause(part_a, part_b, verdict_pause_sec, raw_wav)
            tts_info["output_wav"] = str(raw_wav)
            tts_info["verdict_pause_sec"] = verdict_pause_sec
    else:
        tts_info = synthesize_speech(
            full_text,
            raw_wav,
            channel_id=script.channel_id,
            language=script.language,
            mode_override=tts_mode,
            project_root=project_root,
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
        speech_rate=speech_rate,
        trim_leading_silence_only=trim_leading_only,
        tail_pad_sec=tail_pad_sec,
    )
    alignment = align_audio(
        clean_wav,
        full_text,
        alignment_json,
        language=script.language,
        engine_override=whisper_engine,
    )

    # Mix single subtle 58Hz sub-thud (-18 dB) exactly once at the start of the `is_verdict: true` scene
    verdict_thud_sec: float | None = None
    if verdict_idx is not None:
        thud_wav = ensure_verdict_sub_thud(project_root)
        pre_token_count = sum(max(1, len(tokenize_script_text(s.text))) for s in script.scenes[:verdict_idx])
        if 0 < pre_token_count < len(alignment.words):
            verdict_thud_sec = float(alignment.words[pre_token_count].start)
        else:
            verdict_thud_sec = max(0.0, alignment.duration_sec * (verdict_idx / max(1, len(script.scenes))))
        verdict_thud_db = float(audio_profile.get("verdict_thud_db", -18.0))
        _mix_verdict_thud_at_time(
            clean_wav,
            thud_wav,
            start_sec=verdict_thud_sec,
            gain_db=verdict_thud_db,
        )

    tail_check = check_audio_tail_integrity(
        clean_wav,
        alignment,
        tail_pad_sec=tail_pad_sec,
    )
    export_srt_from_alignment(alignment, srt_path)
    deadair = run_deadair_report(srt_path, deadair_json)

    return {
        "tts": tts_info,
        "audio_profile": audio_profile,
        "voice_clean_wav": str(clean_wav),
        "alignment_json": str(alignment_json),
        "srt_path": str(srt_path),
        "deadair_report_json": str(deadair_json),
        "deadair_cuts": len(deadair.get("cuts", [])),
        "audio_metrics": metrics.model_dump(),
        "tail_integrity": tail_check,
        "verdict_thud_sec": verdict_thud_sec,
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Run Stage 2 Audio & Sync pipeline (TTS + FFmpeg + Whisper).")
    parser.add_argument("--episode-dir", type=Path, required=True, help="Episode directory")
    parser.add_argument("--tts-mode", default=None, help="Optional TTS mode override")
    parser.add_argument("--whisper-engine", default=None, help="Optional Whisper engine override")
    args = parser.parse_args(argv)

    res = run_audio_sync_stage(
        args.episode_dir.resolve(),
        tts_mode=args.tts_mode,
        whisper_engine=args.whisper_engine,
    )
    m = res["audio_metrics"]
    print(
        f"[audio_processor] DONE dur={m['duration_sec']}s lufs={m['integrated_lufs']} "
        f"speech_rate={res['audio_profile'].get('speech_rate', 1.0)} -> {res['voice_clean_wav']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

