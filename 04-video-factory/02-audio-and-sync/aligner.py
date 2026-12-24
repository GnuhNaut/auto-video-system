"""Word-level alignment (WhisperX / faster-whisper / cli / mock) + exact-script mapping + SRT export + deadair.py."""

from __future__ import annotations

import difflib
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


def _normalize_align_token(token: str) -> str:
    """Strip punctuation and lowercase for difflib anchor alignment."""
    cleaned = re.sub(r"[^\w]+", "", token.lower(), flags=re.UNICODE)
    return cleaned if cleaned else f"\x00{token.lower()}"


def _token_weight(token: str) -> float:
    cleaned = re.sub(r"[^\w]+", "", token, flags=re.UNICODE)
    return float(max(1, len(cleaned) or len(token)))


def _distribute_span(tokens: list[str], start: float, end: float) -> list[tuple[float, float]]:
    if not tokens:
        return []
    safe_end = max(end, start + 0.01 * len(tokens))
    total_dur = safe_end - start
    weights = [_token_weight(t) for t in tokens]
    weight_sum = sum(weights) or float(len(tokens))
    spans: list[tuple[float, float]] = []
    cur = start
    for idx, w in enumerate(weights):
        nxt = safe_end if idx == len(weights) - 1 else cur + total_dur * (w / weight_sum)
        spans.append((cur, max(cur + 0.01, nxt)))
        cur = nxt
    return spans


def map_whisper_timings_to_script(
    whisper_words: list[WordTiming],
    script_text: str,
    *,
    total_duration: float | None = None,
) -> list[WordTiming]:
    """Project Whisper word timings onto 100% verbatim tokens from script_text.

    - Never displays Whisper's guessed words.
    - Uses difflib.SequenceMatcher on normalized tokens to anchor exact matches.
    - Smoothly interpolates mismatched/expanded spans (e.g. 'CAHN' vs 'Công An Hà Nội',
      'thắng 4-0' vs 'tháng 4 không') by token length between adjacent anchors.
    - Guarantees strictly monotonic timestamps with `end > start` for every word.
    """
    script_tokens = re.findall(r"\S+", script_text.strip())
    if not script_tokens:
        return list(whisper_words)

    if not whisper_words:
        dur = max(0.2, float(total_duration or len(script_tokens) * 0.25))
        spans = _distribute_span(script_tokens, 0.0, dur)
        return [
            WordTiming(word=tok, start=round(s, 3), end=round(max(s + 0.01, e), 3))
            for tok, (s, e) in zip(script_tokens, spans)
        ]

    max_end = max(
        float(total_duration or 0.0),
        max(float(w.end) for w in whisper_words),
        0.1,
    )
    norm_script = [_normalize_align_token(t) for t in script_tokens]
    norm_whisper = [_normalize_align_token(w.word) for w in whisper_words]

    n = len(script_tokens)
    raw_spans: list[tuple[float, float] | None] = [None] * n
    matcher = difflib.SequenceMatcher(None, norm_script, norm_whisper, autojunk=False)

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                w = whisper_words[j1 + offset]
                s = max(0.0, float(w.start))
                e = max(s + 0.01, float(w.end))
                raw_spans[i1 + offset] = (s, e)
        elif tag == "replace":
            w_start = max(0.0, float(whisper_words[j1].start))
            w_end = max(w_start + 0.01 * (i2 - i1), float(whisper_words[j2 - 1].end))
            distributed = _distribute_span(script_tokens[i1:i2], w_start, w_end)
            for offset, span in enumerate(distributed):
                raw_spans[i1 + offset] = span
        # "delete" stays None for gap interpolation; "insert" is extra Whisper output ignored

    # Interpolate any unmapped ("delete") runs between their immediate anchors
    idx = 0
    while idx < n:
        if raw_spans[idx] is not None:
            idx += 1
            continue
        run_start = idx
        while idx < n and raw_spans[idx] is None:
            idx += 1
        run_end = idx
        count = run_end - run_start

        left_t = raw_spans[run_start - 1][1] if run_start > 0 and raw_spans[run_start - 1] is not None else 0.0
        right_t = raw_spans[run_end][0] if run_end < n and raw_spans[run_end] is not None else max_end

        if right_t - left_t >= 0.015 * count:
            distributed = _distribute_span(script_tokens[run_start:run_end], left_t, right_t)
            for offset, span in enumerate(distributed):
                raw_spans[run_start + offset] = span
        else:
            # Tight/zero gap between anchors: borrow room cleanly from adjacent anchor(s)
            grp_start = run_start - 1 if run_start > 0 and raw_spans[run_start - 1] is not None else run_start
            grp_end = run_end + 1 if run_end < n and raw_spans[run_end] is not None else run_end
            win_start = raw_spans[grp_start][0] if grp_start < run_start and raw_spans[grp_start] is not None else left_t
            win_end = raw_spans[grp_end - 1][1] if grp_end > run_end and raw_spans[grp_end - 1] is not None else right_t
            if win_end <= win_start:
                win_end = win_start + 0.04 * (grp_end - grp_start)
            distributed = _distribute_span(script_tokens[grp_start:grp_end], win_start, win_end)
            for offset, span in enumerate(distributed):
                raw_spans[grp_start + offset] = span

    # Enforce strict monotonic progression with end > start after 3-decimal rounding
    result: list[WordTiming] = []
    prev_end = 0.0
    for tok, span in zip(script_tokens, raw_spans):
        s_raw, e_raw = span if span is not None else (prev_end, prev_end + 0.05)
        s = round(max(prev_end, max(0.0, s_raw)), 3)
        e = round(max(s + 0.01, e_raw), 3)
        if e <= s:
            e = round(s + 0.01, 3)
        result.append(WordTiming(word=tok, start=s, end=e))
        prev_end = e

    return result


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

    Always maps Whisper timings back onto 100% verbatim words from `script_text` so
    misheard ASR text never appears in subtitles or captions.
    Never silently falls back to mock; mock alignment runs ONLY when engine == 'mock'.
    """
    engine = (engine_override or get_env("WHISPER_ENGINE", "faster-whisper")).strip().lower()
    model_name = get_env("WHISPER_MODEL", "large-v3-turbo")
    device = get_env("WHISPER_DEVICE", "cpu")

    if engine == "mock":
        doc = _mock_align(wav_path, script_text)
    elif engine == "faster-whisper":
        raw_doc = _align_faster_whisper(wav_path, model_name, device, language)
        mapped = map_whisper_timings_to_script(raw_doc.words, script_text, total_duration=raw_doc.duration_sec)
        doc = AlignmentDocument(duration_sec=round(max(raw_doc.duration_sec, mapped[-1].end), 3), words=mapped)
    elif engine == "whisperx":
        raw_doc = _align_whisperx(wav_path, model_name, device, language)
        mapped = map_whisper_timings_to_script(raw_doc.words, script_text, total_duration=raw_doc.duration_sec)
        doc = AlignmentDocument(duration_sec=round(max(raw_doc.duration_sec, mapped[-1].end), 3), words=mapped)
    elif engine == "cli":
        raw_doc = _align_cli(wav_path, output_alignment_json, model_name, language, cmd_template=whisper_cmd_override)
        mapped = map_whisper_timings_to_script(raw_doc.words, script_text, total_duration=raw_doc.duration_sec)
        doc = AlignmentDocument(duration_sec=round(max(raw_doc.duration_sec, mapped[-1].end), 3), words=mapped)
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
    words_per_cue: int = 6,
) -> Path:
    """Export clean .srt subtitles grouped into balanced 5-7 word beats with tail locked to duration_sec."""
    output_srt.parent.mkdir(parents=True, exist_ok=True)
    words = alignment.words
    chunks: list[list[WordTiming]] = []
    cur: list[WordTiming] = []
    target = max(5, min(7, words_per_cue))

    for idx, w in enumerate(words):
        cur.append(w)
        ends_sentence = bool(re.search(r"[.?!;:]$", w.word))
        ends_clause = w.word.endswith(",")
        next_w = words[idx + 1] if idx + 1 < len(words) else None
        remaining = len(words) - 1 - idx

        if ends_sentence and len(cur) >= 4:
            chunks.append(cur)
            cur = []
        elif ends_clause and len(cur) >= 5:
            chunks.append(cur)
            cur = []
        elif len(cur) >= 7:
            chunks.append(cur)
            cur = []
        elif len(cur) >= target:
            if next_w and re.search(r"[.?!;:,]$", next_w.word):
                continue
            if remaining >= 4:
                chunks.append(cur)
                cur = []

    if cur:
        chunks.append(cur)

    # Merge any trailing short 1-3 word fragment into the preceding block so final cues stay balanced
    if len(chunks) >= 2 and len(chunks[-1]) <= 3 and len(chunks[-2]) + len(chunks[-1]) <= 8:
        chunks[-2].extend(chunks[-1])
        chunks.pop()

    blocks: list[str] = []
    for cue_idx, chunk in enumerate(chunks, start=1):
        start_ts = _fmt_srt_time(chunk[0].start)
        end_sec = max(chunk[-1].end, alignment.duration_sec) if cue_idx == len(chunks) else chunk[-1].end
        end_ts = _fmt_srt_time(end_sec)
        text = " ".join(w.word for w in chunk)
        blocks.append(f"{cue_idx}\n{start_ts} --> {end_ts}\n{text}\n")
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
