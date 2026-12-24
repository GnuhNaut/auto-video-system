"""Word-level alignment (WhisperX / faster-whisper / cli / mock) + SRT export + deadair.py integration."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
DEADAIR_PY = (
    PROJECT_ROOT
    / "01-skills-and-governance"
    / "skills-official"
    / "youtube-agent-skill"
    / "skills"
    / "yt-edit"
    / "deadair.py"
)

for p in (str(HERE), str(SCHEMAS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from engine_discovery import get_env  # noqa: E402
from models import AlignmentDocument, WordTiming  # noqa: E402


def _wav_duration_sec(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return max(0.1, frames / float(rate))


def _mock_align(wav_path: Path, text: str) -> AlignmentDocument:
    duration = round(_wav_duration_sec(wav_path), 3)
    tokens = re.findall(r"\S+", text.strip()) or ["audio"]
    step = duration / len(tokens)
    words: list[WordTiming] = []
    for idx, tok in enumerate(tokens):
        start = round(idx * step, 3)
        end = round(min(duration, (idx + 1) * step), 3)
        words.append(WordTiming(word=tok, start=start, end=max(start + 0.01, end)))
    return AlignmentDocument(duration_sec=duration, words=words)


def _align_faster_whisper(wav_path: Path, model_name: str, device: str, language: str) -> AlignmentDocument:
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "faster-whisper is not installed in this Python environment. "
            "Install it or explicitly pass engine='mock' for tests."
        ) from exc

    compute_type = "float16" if device == "cuda" else "int8"
    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segments, info = model.transcribe(str(wav_path), language=language, word_timestamps=True)
    words: list[WordTiming] = []
    for seg in segments:
        for w in getattr(seg, "words", []) or []:
            tok = str(w.word).strip()
            if tok:
                words.append(WordTiming(word=tok, start=round(float(w.start), 3), end=round(float(w.end), 3)))
    dur = round(float(getattr(info, "duration", 0.0) or _wav_duration_sec(wav_path)), 3)
    if not words:
        raise RuntimeError("faster-whisper returned 0 aligned words")
    return AlignmentDocument(duration_sec=dur, words=words)


def _align_whisperx(wav_path: Path, model_name: str, device: str, language: str) -> AlignmentDocument:
    try:
        import whisperx  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "whisperx is not installed in this Python environment. "
            "Install it or explicitly pass engine='mock' for tests."
        ) from exc

    model = whisperx.load_model(model_name, device)
    audio = whisperx.load_audio(str(wav_path))
    result = model.transcribe(audio, language=language)
    align_model, metadata = whisperx.load_align_model(language_code=language, device=device)
    aligned = whisperx.align(result["segments"], align_model, metadata, audio, device)
    words = [
        WordTiming(
            word=str(w["word"]).strip(),
            start=round(float(w["start"]), 3),
            end=round(float(w["end"]), 3),
        )
        for w in aligned.get("word_segments", [])
        if str(w.get("word", "")).strip() and "start" in w and "end" in w
    ]
    if not words:
        raise RuntimeError("whisperx returned 0 aligned words")
    dur = round(_wav_duration_sec(wav_path), 3)
    return AlignmentDocument(duration_sec=dur, words=words)


def _parse_cli_alignment_json(json_path: Path, wav_path: Path) -> AlignmentDocument:
    raw = json.loads(json_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and "duration_sec" in raw and "words" in raw:
        return AlignmentDocument.model_validate(raw)

    # Support standard whisper / whisperx JSON with segments[].words[] or word_segments[]
    words: list[WordTiming] = []
    if isinstance(raw, dict) and isinstance(raw.get("word_segments"), list):
        for w in raw["word_segments"]:
            tok = str(w.get("word", "")).strip()
            if tok and "start" in w and "end" in w:
                words.append(WordTiming(word=tok, start=float(w["start"]), end=float(w["end"])))
    elif isinstance(raw, dict) and isinstance(raw.get("segments"), list):
        for seg in raw["segments"]:
            seg_words = seg.get("words") or []
            if seg_words:
                for w in seg_words:
                    tok = str(w.get("word", "")).strip()
                    if tok and "start" in w and "end" in w:
                        words.append(WordTiming(word=tok, start=float(w["start"]), end=float(w["end"])))
            else:
                tok = str(seg.get("text", "")).strip()
                if tok and "start" in seg and "end" in seg:
                    words.append(WordTiming(word=tok, start=float(seg["start"]), end=float(seg["end"])))
    if not words:
        raise RuntimeError(f"WHISPER_CMD output JSON at {json_path} contained no valid words")
    dur = round(_wav_duration_sec(wav_path), 3)
    return AlignmentDocument(duration_sec=dur, words=words)


def _align_cli(
    wav_path: Path,
    output_alignment_json: Path,
    model_name: str,
    language: str,
    cmd_template: str | None = None,
) -> AlignmentDocument:
    tmpl = (cmd_template or get_env("WHISPER_CMD", "")).strip()
    if not tmpl:
        raise RuntimeError(
            "WHISPER_ENGINE='cli' requires WHISPER_CMD in .env "
            "(supports {wav}, {out_json}, {lang}, {model})."
        )
    output_alignment_json.parent.mkdir(parents=True, exist_ok=True)
    formatted = tmpl.format(
        wav=str(wav_path),
        out_json=str(output_alignment_json),
        lang=language,
        model=model_name,
    )
    raw_args = shlex.split(formatted, posix=(os.name != "nt"))
    args = [
        tok[1:-1] if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ('"', "'") else tok
        for tok in raw_args
    ]
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"WHISPER_CMD failed (rc={proc.returncode}): {(proc.stderr or proc.stdout).strip()[:400]}")
    if not output_alignment_json.is_file():
        raise FileNotFoundError(f"WHISPER_CMD exited 0 but did not write {output_alignment_json}")
    return _parse_cli_alignment_json(output_alignment_json, wav_path)


def align_audio(
    wav_path: Path,
    script_text: str,
    output_alignment_json: Path,
    *,
    language: str = "en",
    engine_override: str | None = None,
    whisper_cmd_override: str | None = None,
) -> AlignmentDocument:
    """Produce word-level alignment.json validated against AlignmentDocument.

    Never silently falls back to mock; mock alignment runs ONLY when engine == 'mock'.
    """
    engine = (engine_override or get_env("WHISPER_ENGINE", "faster-whisper")).strip().lower()
    model_name = get_env("WHISPER_MODEL", "large-v3-turbo")
    device = get_env("WHISPER_DEVICE", "cpu")

    if engine == "mock":
        doc = _mock_align(wav_path, script_text)
    elif engine == "faster-whisper":
        doc = _align_faster_whisper(wav_path, model_name, device, language)
    elif engine == "whisperx":
        doc = _align_whisperx(wav_path, model_name, device, language)
    elif engine == "cli":
        doc = _align_cli(wav_path, output_alignment_json, model_name, language, cmd_template=whisper_cmd_override)
    else:
        raise ValueError(f"Unsupported WHISPER_ENGINE '{engine}'. Expected: faster-whisper | whisperx | cli | mock.")

    output_alignment_json.parent.mkdir(parents=True, exist_ok=True)
    output_alignment_json.write_text(doc.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return doc


def _fmt_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def export_srt_from_alignment(
    alignment: AlignmentDocument,
    output_srt: Path,
    words_per_cue: int = 7,
) -> Path:
    """Export clean .srt subtitles grouped from word-level alignment."""
    output_srt.parent.mkdir(parents=True, exist_ok=True)
    blocks: list[str] = []
    words = alignment.words
    cue_idx = 1
    for i in range(0, len(words), words_per_cue):
        chunk = words[i : i + words_per_cue]
        if not chunk:
            continue
        start_ts = _fmt_srt_time(chunk[0].start)
        end_ts = _fmt_srt_time(chunk[-1].end)
        text = " ".join(w.word for w in chunk)
        blocks.append(f"{cue_idx}\n{start_ts} --> {end_ts}\n{text}\n")
        cue_idx += 1
    output_srt.write_text("\n".join(blocks), encoding="utf-8")
    return output_srt


def run_deadair_report(srt_path: Path, output_json: Path, floor_sec: float = 0.45) -> dict[str, Any]:
    """Invoke official youtube-agent-skill deadair.py --json on the generated .srt."""
    if not DEADAIR_PY.is_file():
        raise FileNotFoundError(f"Official deadair.py not found: {DEADAIR_PY}")
    proc = subprocess.run(
        [sys.executable, str(DEADAIR_PY), str(srt_path), "--floor", str(floor_sec), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"deadair.py failed: {(proc.stderr or proc.stdout).strip()}")
    data = json.loads(proc.stdout)
    output_json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data
