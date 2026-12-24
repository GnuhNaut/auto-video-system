#!/usr/bin/env python3
"""CLI bridge for local faster-whisper (running on system Python 3.11 + CUDA).

Invoked by `aligner.py` when `WHISPER_ENGINE=cli`.
Produces `alignment.json` matching `AlignmentDocument` (`duration_sec`, `words`).
"""

from __future__ import annotations

import argparse
import json
import os
import wave
from pathlib import Path

os.environ.setdefault("HF_HOME", r"E:\Cache\ai_models\hf")
os.environ.setdefault("HF_HUB_CACHE", r"E:\Cache\ai_models\hf\hub")


def _wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return round(max(0.1, wf.getnframes() / float(wf.getframerate())), 3)


def _pick_download_root(model_name: str) -> str | None:
    autosub_cache = Path(r"E:\autosub\cache\models")
    hf_hub = Path(r"E:\Cache\ai_models\hf\hub")
    expected = f"models--Systran--faster-whisper-{model_name}"
    if (hf_hub / expected).is_dir():
        return str(hf_hub)
    if (autosub_cache / expected).is_dir():
        return str(autosub_cache)
    return str(hf_hub) if hf_hub.is_dir() else None


def main() -> int:
    parser = argparse.ArgumentParser(description="faster-whisper CLI bridge for auto-video-system.")
    parser.add_argument("--wav", type=Path, required=True, help="Input WAV path")
    parser.add_argument("--out-json", type=Path, required=True, help="Output alignment.json path")
    parser.add_argument("--lang", default="vi", help="Language code (e.g. vi, en)")
    parser.add_argument("--model", default="small", help="faster-whisper model name")
    parser.add_argument("--device", default="cuda", help="cuda or cpu")
    args = parser.parse_args()

    from faster_whisper import WhisperModel  # type: ignore

    compute_type = "float16" if args.device == "cuda" else "int8"
    download_root = _pick_download_root(args.model)
    model = WhisperModel(
        args.model,
        device=args.device,
        compute_type=compute_type,
        download_root=download_root,
    )
    segments, info = model.transcribe(
        str(args.wav),
        language=args.lang,
        word_timestamps=True,
        vad_filter=False,
    )

    words = []
    for seg in segments:
        for w in getattr(seg, "words", []) or []:
            tok = str(w.word).strip()
            if tok:
                start = round(max(0.0, float(w.start)), 3)
                end = round(max(start + 0.01, float(w.end)), 3)
                words.append({"word": tok, "start": start, "end": end})

    duration_sec = round(float(getattr(info, "duration", 0.0) or _wav_duration(args.wav)), 3)
    if not words:
        raise RuntimeError("faster-whisper returned 0 aligned words.")

    payload = {"duration_sec": duration_sec, "words": words}
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[whisper_cli_bridge] Aligned {len(words)} words ({duration_sec:.2f}s, model={args.model}) -> {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
