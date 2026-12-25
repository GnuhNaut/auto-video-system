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


def ensure_dong_ta_sfx(
    project_root: Path = PROJECT_ROOT,
    *,
    sample_rate: int = 48000,
) -> dict[str, Path]:
    """Ensure the 4 clean broadcast micro-SFX WAVs for `dong_ta` exist in `_runtime/media-library/sfx/`."""
    sfx_dir = project_root / "_runtime" / "media-library" / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "whoosh": sfx_dir / "dong_ta_whoosh.wav",
        "slash": sfx_dir / "dong_ta_slash.wav",
        "tick": sfx_dir / "dong_ta_tick.wav",
        "thud": sfx_dir / "dong_ta_thud.wav",
    }
    if all(p.is_file() and p.stat().st_size > 2000 for p in paths.values()):
        return paths

    rng = np.random.default_rng(42)

    def _save(p: Path, mono: np.ndarray) -> None:
        if p.is_file() and p.stat().st_size > 2000:
            return
        peak = float(np.max(np.abs(mono))) or 1.0
        norm = (mono / peak) * 0.85
        stereo = np.stack([norm, norm], axis=1)
        pcm = np.clip(stereo * 32767.0, -32767.0, 32767.0).astype("<i2")
        with wave.open(str(p), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm.tobytes())

    # 1. whoosh (0.22s filtered sweep)
    n = int(0.22 * sample_rate)
    t = np.arange(n, dtype=np.float64) / sample_rate
    w_noise = rng.standard_normal(n)
    env = np.sin(math.pi * (t / 0.22)) ** 1.4
    _save(paths["whoosh"], _one_pole_lowpass(w_noise, 1400.0, sample_rate) * env)

    # 2. slash (0.18s crisp snap/brush)
    n = int(0.18 * sample_rate)
    t = np.arange(n, dtype=np.float64) / sample_rate
    s_noise = rng.standard_normal(n)
    s_env = np.minimum(1.0, t / 0.006) * np.exp(-t * 24.0)
    sweep = np.sin(2.0 * math.pi * (1200.0 * t - 3200.0 * (t**2))) * np.exp(-t * 32.0) * 0.45
    _save(paths["slash"], (_one_pole_lowpass(s_noise, 2600.0, sample_rate) + sweep) * s_env)

    # 3. tick (0.09s tight electronic click)
    n = int(0.09 * sample_rate)
    t = np.arange(n, dtype=np.float64) / sample_rate
    tick = (np.sin(2.0 * math.pi * 1650.0 * t) * 0.7 + np.sin(2.0 * math.pi * 3300.0 * t) * 0.3) * np.minimum(1.0, t / 0.002) * np.exp(-t * 65.0)
    _save(paths["tick"], tick)

    # 4. thud (0.30s 62Hz sub-bass)
    n = int(0.30 * sample_rate)
    t = np.arange(n, dtype=np.float64) / sample_rate
    phase = 2.0 * math.pi * (62.0 * t + 5.0 * 0.05 * (1.0 - np.exp(-t / 0.05)))
    thud = np.sin(phase) * np.minimum(1.0, t / 0.006) * np.exp(-t * 13.5)
    _save(paths["thud"], thud)
    return paths


def _concat_many_wavs_with_gap(
    wav_paths: list[Path],
    gap_sec: float,
    out_wav: Path,
) -> list[dict[str, float]]:
    """Concatenate processed 48kHz stereo WAVs with exact `gap_sec` silence between segments, returning exact timings."""
    if not wav_paths:
        raise ValueError("wav_paths must not be empty")
    chunks: list[np.ndarray] = []
    timings: list[dict[str, float]] = []
    sr_ref = 48000
    nch_ref = 2
    cursor_sec = 0.0

    for idx, wp in enumerate(wav_paths):
        with wave.open(str(wp), "rb") as wf:
            sr = wf.getframerate()
            nch = wf.getnchannels()
            raw = wf.readframes(wf.getnframes())
        if idx == 0:
            sr_ref, nch_ref = sr, nch
        arr = np.frombuffer(raw, dtype="<i2").reshape(-1, nch)
        dur = len(arr) / float(sr)
        timings.append({"start_sec": round(cursor_sec, 4), "duration_sec": round(dur, 4)})
        chunks.append(arr)
        cursor_sec += dur
        if idx < len(wav_paths) - 1 and gap_sec > 0.0:
            gap_n = int(round(gap_sec * sr_ref))
            chunks.append(np.zeros((gap_n, nch_ref), dtype="<i2"))
            cursor_sec += gap_n / float(sr_ref)

    merged = np.concatenate(chunks, axis=0)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(nch_ref)
        wf.setsampwidth(2)
        wf.setframerate(sr_ref)
        wf.writeframes(merged.tobytes())
    return timings


def _find_pivot_timestamp_sec(
    script: ScriptDocument,
    alignment: Any,
) -> float | None:
    """Locate the exact spoken start timestamp of Beat 1's `display_data.pivot_word` (e.g. 'Nhưng')."""
    if not script.scenes:
        return None
    dd0 = script.scenes[0].display_data or {}
    pivot_word = str(dd0.get("pivot_word") or "").strip().lower()
    if not pivot_word:
        return None
    beat1_len = len(tokenize_script_text(script.scenes[0].text))
    search_slice = alignment.words[: max(1, min(len(alignment.words), beat1_len + 2))]
    norm_pivot = re.sub(r"[^\w]+", "", pivot_word, flags=re.UNICODE)
    for w in search_slice:
        norm_w = re.sub(r"[^\w]+", "", w.word.lower(), flags=re.UNICODE)
        if norm_w == norm_pivot:
            return round(float(w.start), 4)
    return None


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
    segment_mode = str(audio_profile.get("segment_mode") or "single_track").strip().lower()
    segment_gap_sec = float(audio_profile.get("segment_gap_sec", 0.10))

    if str(audio_profile.get("bgm_mode") or "").lower() == "sports_pulse":
        ensure_sports_pulse_bgm(project_root)

    assets_dir = episode_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = assets_dir / "voice_raw.wav"
    clean_wav = assets_dir / "voice_clean.wav"
    alignment_json = episode_dir / "alignment.json"
    srt_path = episode_dir / "output" / f"{script.episode_id}.srt"
    deadair_json = episode_dir / "deadair_report.json"

    segment_timings: list[dict[str, Any]] = []
    verdict_idx = next((i for i, sc in enumerate(script.scenes) if sc.is_verdict and i > 0), None)

    if segment_mode == "per_scene":
        # 5-Segment WAV + Exact Duration mode (used by `dong_ta`):
        # Synthesize each beat individually -> leading-only silence trim (ZERO `areverse`) -> loudnorm -> concat with gap
        seg_clean_paths: list[Path] = []
        tts_info: dict[str, Any] = {}
        with tempfile.TemporaryDirectory() as tmp_d:
            tmp_root = Path(tmp_d)
            lufs_vals: list[float] = []
            tp_vals: list[float] = []
            for idx, sc in enumerate(script.scenes):
                seg_raw = tmp_root / f"seg_{idx:02d}_raw.wav"
                seg_clean = assets_dir / f"{idx + 1:02d}_{sc.id}.wav"
                info = synthesize_speech(
                    sc.text.strip(),
                    seg_raw,
                    channel_id=script.channel_id,
                    language=script.language,
                    mode_override=tts_mode,
                    project_root=project_root,
                )
                if idx == 0:
                    tts_info = dict(info)
                seg_tail = tail_pad_sec if idx == len(script.scenes) - 1 else 0.05
                m_seg = process_voice_audio(
                    seg_raw,
                    seg_clean,
                    aspect_ratio=script.aspect_ratio,
                    target_lufs=target_lufs,
                    true_peak_dbtp=true_peak_dbtp,
                    lra=lra,
                    sample_rate=sample_rate,
                    channels=channels,
                    speech_rate=speech_rate,
                    trim_leading_silence_only=trim_leading_only,
                    tail_pad_sec=seg_tail,
                )
                lufs_vals.append(m_seg.integrated_lufs)
                tp_vals.append(m_seg.true_peak_dbtp)
                seg_clean_paths.append(seg_clean)
            raw_timings = _concat_many_wavs_with_gap(seg_clean_paths, segment_gap_sec, clean_wav)
            shutil.copy2(clean_wav, raw_wav)
            for sc, tm in zip(script.scenes, raw_timings):
                segment_timings.append({"scene_id": sc.id, **tm})
            metrics = AudioMetrics(
                integrated_lufs=round(sum(lufs_vals) / max(1, len(lufs_vals)), 2),
                true_peak_dbtp=round(max(tp_vals) if tp_vals else true_peak_dbtp, 2),
                duration_sec=_wav_duration(clean_wav),
                metadata_stripped=True,
            )
            tts_info["output_wav"] = str(clean_wav)
            tts_info["segment_mode"] = "per_scene"
    else:
        # Insert an exact dramatic pause before the first `is_verdict: true` scene when configured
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

    pivot_sec = _find_pivot_timestamp_sec(script, alignment)
    sfx_events_mixed: list[dict[str, Any]] = []

    # Frame-Synced Micro-SFX Choreography (e.g. `dong_ta`: slash at pivotFrame, whoosh/tick at Beats 2-4, thud at Beat 5)
    if str(audio_profile.get("sfx_events_mode") or "").lower() == "choreography" and bool(
        audio_profile.get("enable_sfx", False)
    ):
        sfx_map = ensure_dong_ta_sfx(project_root)
        # 1. Slash right at Beat 1 pivot_word
        if pivot_sec is not None:
            _mix_verdict_thud_at_time(clean_wav, sfx_map["slash"], start_sec=pivot_sec, gain_db=-19.0)
            sfx_events_mixed.append({"sfx": "dong_ta_slash", "time_sec": pivot_sec, "gain_db": -19.0})
        # 2. Beats 2-4 micro-SFX (whoosh or tick) & Beat 5 thud
        cursor_tok = 0
        for idx, sc in enumerate(script.scenes):
            tok_n = max(1, len(tokenize_script_text(sc.text)))
            sc_start = (
                float(segment_timings[idx]["start_sec"])
                if idx < len(segment_timings)
                else (float(alignment.words[min(cursor_tok, len(alignment.words) - 1)].start) if alignment.words else 0.0)
            )
            cursor_tok += tok_n
            if idx == 0:
                continue
            dd = sc.display_data or {}
            prim = str(dd.get("motion_primitive") or "").lower()
            cue = str(dd.get("sfx_cue") or "").lower()
            if idx == len(script.scenes) - 1 or prim == "verdict_stamp" or sc.is_verdict:
                _mix_verdict_thud_at_time(clean_wav, sfx_map["thud"], start_sec=sc_start, gain_db=-19.0)
                sfx_events_mixed.append({"sfx": "dong_ta_thud", "time_sec": round(sc_start, 4), "gain_db": -19.0})
            else:
                pick = "tick" if (cue == "tick" or prim in {"odometer_stat", "form_radar"}) else "whoosh"
                _mix_verdict_thud_at_time(clean_wav, sfx_map[pick], start_sec=sc_start, gain_db=-22.0)
                sfx_events_mixed.append({"sfx": f"dong_ta_{pick}", "time_sec": round(sc_start, 4), "gain_db": -22.0})

        # Persist exact choreography timing metadata for Remotion (`pivot_sec`, `segment_timings`)
        (episode_dir / "audio_choreography.json").write_text(
            json.dumps(
                {
                    "pivot_sec": pivot_sec,
                    "segment_timings": segment_timings,
                    "sfx_events_mixed": sfx_events_mixed,
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

    # Mix single subtle 58Hz sub-thud (-18 dB) for standard channels (e.g. football_reels_vi)
    verdict_thud_sec: float | None = None
    if verdict_idx is not None and str(audio_profile.get("sfx_events_mode") or "").lower() != "choreography":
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

    min_margin = 0.04 if segment_mode == "per_scene" else 0.20
    tail_check = check_audio_tail_integrity(
        clean_wav,
        alignment,
        min_tail_margin=min_margin,
        tail_pad_sec=tail_pad_sec,
    )
    sub_range = audio_profile.get("subtitle_words_range")
    if isinstance(sub_range, list) and len(sub_range) == 2:
        export_srt_from_alignment(alignment, srt_path, min_words=int(sub_range[0]), max_words=int(sub_range[1]))
    else:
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
        "pivot_sec": pivot_sec,
        "segment_timings": segment_timings,
        "sfx_events_mixed": sfx_events_mixed,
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

