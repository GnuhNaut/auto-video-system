#!/usr/bin/env python3
"""CLI bridge for local VieNeu-TTS (running on system Python 3.11 + CUDA RTX 3060).

Invoked by `tts_adapter.py` when `VIENEU_TTS_MODE=cli`.
Reads UTF-8 narration text from `--text-file`, resolves reference voice WAV
(e.g. `hai_dang` -> `D:\\Workspace\\vieneu-studio\\custom_voices\\Hải Đăng.wav`),
synthesizes speech via `vieneu.Vieneu`, and writes the output WAV file.
"""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

# Point HuggingFace / Torch caches to existing local model caches before importing vieneu
os.environ.setdefault("HF_HOME", r"E:\Cache\ai_models\hf")
os.environ.setdefault("HF_HUB_CACHE", r"E:\Cache\ai_models\hf\hub")
os.environ.setdefault("TORCH_HOME", r"E:\Cache\ai_models\torch")

DEFAULT_VOICES_DIR = Path(r"D:\Workspace\vieneu-studio\custom_voices")
VOICE_ALIASES: dict[str, str] = {
    "hai_dang": "Hải Đăng.wav",
    "hải đăng": "Hải Đăng.wav",
    "nhat_phong": "Nhật Phong - Nam - Miền Bắc.wav",
    "nhật phong": "Nhật Phong - Nam - Miền Bắc.wav",
    "adam_nam": "Adam Nói - Nam - Miền Nam.wav",
    "adam_toptop": "Adam top top.wav",
}
PRESET_VOICE_ALIASES: dict[str, str] = {
    "truc_ly": "Trúc Ly",
    "trúc ly": "Trúc Ly",
    "truc ly": "Trúc Ly",
    "mai_anh": "Mai Anh",
    "mai anh": "Mai Anh",
    "thien_minh": "Thiện Minh",
    "thiện minh": "Thiện Minh",
    "ngoc_huyen": "Ngọc Huyền",
    "ngọc huyền": "Ngọc Huyền",
    "doan_trang": "Đoan Trang",
    "đoan trang": "Đoan Trang",
    "xuan_vinh": "Xuân Vĩnh",
    "xuân vĩnh": "Xuân Vĩnh",
}


def resolve_ref_audio(voice_arg: str) -> Path:
    candidate = Path(voice_arg)
    if candidate.is_file():
        return candidate
    key = voice_arg.strip().lower()
    if key in VOICE_ALIASES:
        aliased = DEFAULT_VOICES_DIR / VOICE_ALIASES[key]
        if aliased.is_file():
            return aliased
    direct = DEFAULT_VOICES_DIR / f"{voice_arg.strip()}.wav"
    if direct.is_file():
        return direct
    raise FileNotFoundError(
        f"VieNeu reference voice '{voice_arg}' not found (checked direct path and {DEFAULT_VOICES_DIR})."
    )


def resolve_voice_target(voice_arg: str) -> tuple[str, str | Path]:
    """Resolve voice argument to either ('preset', '<Preset Name>') or ('ref_audio', Path)."""
    key = voice_arg.strip().lower()
    if key in PRESET_VOICE_ALIASES:
        return ("preset", PRESET_VOICE_ALIASES[key])
    try:
        return ("ref_audio", resolve_ref_audio(voice_arg))
    except FileNotFoundError:
        if voice_arg.strip().startswith("preset:"):
            return ("preset", voice_arg.strip()[len("preset:") :].strip())
        raise


def split_sentences_for_tts(text: str, max_chars: int = 220) -> list[str]:
    """Split long Vietnamese scripts on sentence boundaries so VieNeu-TTS stays crisp and complete."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    raw_parts = re.split(r"(?<=[.!?…])\s+", cleaned)
    chunks: list[str] = []
    buf = ""
    for part in raw_parts:
        part = part.strip()
        if not part:
            continue
        if buf and len(buf) + 1 + len(part) > max_chars:
            chunks.append(buf)
            buf = part
        else:
            buf = f"{buf} {part}".strip() if buf else part
    if buf:
        chunks.append(buf)
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser(description="VieNeu-TTS CLI bridge for auto-video-system.")
    parser.add_argument("--text-file", type=Path, required=True, help="UTF-8 text file to synthesize")
    parser.add_argument("--out", type=Path, required=True, help="Output WAV path")
    parser.add_argument("--voice", default="hai_dang", help="Voice alias or path to reference WAV")
    parser.add_argument("--temperature", type=float, default=0.75)
    parser.add_argument("--pause-sec", type=float, default=0.12, help="Short natural pause between sentences")
    args = parser.parse_args()

    import numpy as np  # type: ignore
    import soundfile as sf  # type: ignore
    from vieneu import Vieneu  # type: ignore

    text = args.text_file.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("Input text file is empty.")

    voice_kind, voice_target = resolve_voice_target(args.voice)
    chunks = split_sentences_for_tts(text)

    tts = Vieneu()
    sample_rate = int(getattr(tts, "sample_rate", 48000))
    pause = np.zeros(int(sample_rate * args.pause_sec), dtype=np.float32)

    segments: list[np.ndarray] = []
    for idx, chunk in enumerate(chunks):
        if voice_kind == "preset":
            audio = tts.infer(
                text=chunk,
                voice=str(voice_target),
                denoise=True,
                temperature=args.temperature,
            )
        else:
            audio = tts.infer(
                text=chunk,
                ref_audio=str(voice_target),
                denoise=True,
                temperature=args.temperature,
            )
        arr = np.asarray(audio, dtype=np.float32).reshape(-1)
        segments.append(arr)
        if idx < len(chunks) - 1 and len(pause) > 0:
            segments.append(pause)

    combined = np.concatenate(segments) if segments else np.zeros(sample_rate, dtype=np.float32)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(args.out), combined, sample_rate)
    dur = len(combined) / float(sample_rate)
    voice_label = str(voice_target) if voice_kind == "preset" else Path(voice_target).name
    print(f"[vieneu_cli_bridge] Synthesized {dur:.2f}s ({len(chunks)} chunks, {voice_kind}={voice_label}) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
