#!/usr/bin/env python3
"""CLI bridge for local faster-whisper (running on system Python 3.11 + CUDA).

Invoked by `aligner.py` when `WHISPER_ENGINE=cli`.
Produces `alignment.json` matching `AlignmentDocument` (`duration_sec`, `words`).
"""

from __future__ import annotations

import argparse
import json
import os
import site
import sys
import wave
from pathlib import Path

os.environ.setdefault("HF_HOME", r"E:\Cache\ai_models\hf")
os.environ.setdefault("HF_HUB_CACHE", r"E:\Cache\ai_models\hf\hub")


def _register_cuda_dll_dirs() -> None:
    """Expose bundled PyTorch / NVIDIA CUDA DLL directories to ctranslate2 on Windows."""
    if os.name != "nt":
        return
    roots: list[Path] = []
    for sp in (*site.getsitepackages(), site.getusersitepackages()):
        if sp:
            roots.append(Path(sp))
    roots.append(Path(sys.prefix) / "Lib" / "site-packages")

    added: set[str] = set()
    for root in roots:
        candidates = [root / "torch" / "lib"]
        nvidia_dir = root / "nvidia"
        if nvidia_dir.is_dir():
            candidates.extend(nvidia_dir.glob("*/bin"))
        for dll_dir in candidates:
            if dll_dir.is_dir():
                norm = str(dll_dir.resolve())
                if norm not in added:
                    added.add(norm)
                    try:
                        os.add_dll_directory(norm)
                    except OSError:
                        pass
                    if norm not in os.environ.get("PATH", ""):
                        os.environ["PATH"] = norm + os.pathsep + os.environ.get("PATH", "")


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

    _register_cuda_dll_dirs()
    from faster_whisper import WhisperModel  # type: ignore

    download_root = _pick_download_root(args.model)

    def _run_transcribe(device: str) -> tuple[list[dict[str, object]], float]:
        compute_type = "float16" if device == "cuda" else "int8"
        model = WhisperModel(
            args.model,
            device=device,
            compute_type=compute_type,
            download_root=download_root,
        )
        segments, info = model.transcribe(
            str(args.wav),
            language=args.lang,
            word_timestamps=True,
            vad_filter=False,
        )
        out_words: list[dict[str, object]] = []
        for seg in segments:
            for w in getattr(seg, "words", []) or []:
                tok = str(w.word).strip()
                if tok:
                    start = round(max(0.0, float(w.start)), 3)
                    end = round(max(start + 0.01, float(w.end)), 3)
                    out_words.append({"word": tok, "start": start, "end": end})
        dur = round(float(getattr(info, "duration", 0.0) or _wav_duration(args.wav)), 3)
        return out_words, dur

    active_device = args.device
    try:
        words, duration_sec = _run_transcribe(active_device)
    except RuntimeError as exc:
        if active_device == "cuda" and ("cublas" in str(exc).lower() or "cudnn" in str(exc).lower() or "cuda" in str(exc).lower()):
            active_device = "cpu"
            words, duration_sec = _run_transcribe("cpu")
        else:
            raise

    if not words:
        raise RuntimeError("faster-whisper returned 0 aligned words.")

    payload = {"duration_sec": duration_sec, "words": words}
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[whisper_cli_bridge] Aligned {len(words)} words ({duration_sec:.2f}s, model={args.model}, device={active_device}) -> {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
