"""Word-level alignment (WhisperX / faster-whisper / cli / mock) + exact-script mapping +
punctuation-first subtitle chunking + audio tail integrity verification + deadair.py integration.
"""

from __future__ import annotations

import difflib
import json
import math
import os
import re
import shlex
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np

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

# Hard sentence break (protects decimal numbers like 2.75 and scorelines like 4-0)
HARD_SENTENCE_END_RE = re.compile(r"(?:\.(?!\d)|[?!;])$")
CLAUSE_COMMA_END_RE = re.compile(r"[,:]$")


def tokenize_script_text(text: str) -> list[str]:
    """Canonical script tokenizer shared by aligner.py and timeline_builder.py for 0.00s drift sync."""
    return re.findall(r"\S+", text.strip())


def _wav_duration_sec(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return max(0.1, frames / float(rate))


def measure_window_rms_dbfs(wav_path: Path, start_sec: float, end_sec: float) -> float:
    """Measure RMS energy in dBFS over `[start_sec, end_sec]` of a 16-bit PCM WAV file."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        nframes = wf.getnframes()
        s_idx = max(0, min(nframes - 1, int(round(start_sec * sr))))
        e_idx = max(s_idx + 1, min(nframes, int(round(end_sec * sr))))
        wf.setpos(s_idx)
        raw = wf.readframes(e_idx - s_idx)

    if not raw:
        return -120.0
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float64)
    if nch > 1 and len(samples) >= nch:
        samples = samples.reshape(-1, nch).mean(axis=1)
    rms = float(np.sqrt(np.mean((samples / 32768.0) ** 2))) if len(samples) > 0 else 0.0
    if rms <= 1e-9:
        return -120.0
    return round(20.0 * math.log10(rms), 2)


def check_audio_tail_integrity(
    wav_path: Path,
    alignment: AlignmentDocument,
    *,
    min_tail_margin: float = 0.20,
    tail_pad_sec: float = 0.35,
    rms_window_sec: float = 0.40,
    min_rms_dbfs: float = -45.0,
) -> dict[str, Any]:
    """Verify audio duration >= last_word.end + 0.20s and pre-pad tail RMS > -45 dBFS."""
    actual_dur = round(_wav_duration_sec(wav_path), 3)
    last_word_end = round(float(alignment.words[-1].end), 3) if alignment.words else 0.0
    margin = round(actual_dur - last_word_end, 3)

    # Measure RMS in the 0.40s window ending at the last spoken word (proves final syllable was not clipped)
    pad_start = max(0.05, actual_dur - max(0.0, tail_pad_sec))
    win_end = min(pad_start, last_word_end) if last_word_end > 0.05 else pad_start
    win_start = max(0.0, win_end - rms_window_sec)
    tail_rms_dbfs = measure_window_rms_dbfs(wav_path, win_start, win_end)

    issues: list[str] = []
    if margin < min_tail_margin:
        issues.append(
            f"Audio tail margin too tight: actual_dur={actual_dur}s vs last_word_end={last_word_end}s "
            f"(margin={margin}s < {min_tail_margin}s)."
        )
    if tail_rms_dbfs <= min_rms_dbfs:
        issues.append(
            f"Pre-pad tail RMS too quiet ({tail_rms_dbfs} dBFS <= {min_rms_dbfs} dBFS over "
            f"[{win_start:.2f}s, {win_end:.2f}s]): final syllable may be clipped."
        )

    return {
        "passed": len(issues) == 0,
        "actual_audio_duration": actual_dur,
        "last_word_end": last_word_end,
        "tail_margin_sec": margin,
        "pre_pad_rms_dbfs": tail_rms_dbfs,
        "issues": issues,
    }


def _normalize_align_token(token: str) -> str:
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
    """Project Whisper word timings onto 100% verbatim tokens from script_text."""
    script_tokens = tokenize_script_text(script_text)
    if not script_tokens:
        return list(whisper_words)

    if not whisper_words:
        dur = max(0.2, float(total_duration or len(script_tokens) * 0.25))
        spans = _distribute_span(script_tokens, 0.0, dur)
        return [
            WordTiming(word=tok, start=round(s, 3), end=round(max(s + 0.01, e), 3))
            for tok, (s, e) in zip(script_tokens, spans)
        ]

    # Cap interpolation right boundary to the spoken Whisper span (not the padded silence tail)
    spoken_end = max(float(w.end) for w in whisper_words)
    max_end = max(spoken_end, 0.1)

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
            n_script = i2 - i1
            n_whisp = j2 - j1
            w_start = max(0.0, float(whisper_words[j1].start))
            w_end_raw = float(whisper_words[j2 - 1].end)
            if n_script >= 4 and (w_end_raw - w_start) < 0.08 * n_script and n_whisp < n_script:
                continue
            w_end = max(w_start + 0.01 * n_script, w_end_raw)
            distributed = _distribute_span(script_tokens[i1:i2], w_start, w_end)
            for offset, span in enumerate(distributed):
                raw_spans[i1 + offset] = span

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
            grp_start = run_start - 1 if run_start > 0 and raw_spans[run_start - 1] is not None else run_start
            grp_end = run_end + 1 if run_end < n and raw_spans[run_end] is not None else run_end
            win_start = raw_spans[grp_start][0] if grp_start < run_start and raw_spans[grp_start] is not None else left_t
            win_end = raw_spans[grp_end - 1][1] if grp_end > run_end and raw_spans[grp_end - 1] is not None else right_t
            if win_end <= win_start:
                win_end = win_start + 0.04 * (grp_end - grp_start)
            distributed = _distribute_span(script_tokens[grp_start:grp_end], win_start, win_end)
            for offset, span in enumerate(distributed):
                raw_spans[grp_start + offset] = span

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


VI_LOCKED_COMPOUNDS: frozenset[str] = frozenset(
    {
        "tân binh",
        "cựu binh",
        "thế trận",
        "cách biệt",
        "sân khách",
        "ngôi đầu",
        "nổ súng",
        "hai đội",
        "cửa trên",
        "vượt rào",
        "hàng thủ",
        "phản công",
        "lượt đi",
        "tỷ số",
        "trung bình",
        "quật ngã",
        "sạch lưới",
        "sân nhà",
        "nhì bảng",
        "hàng công",
        "bất bại",
        "lọt lưới",
        "thắng sâu",
        "thắng nhọc",
        "phòng ngự",
        "trung lộ",
        "khe sườn",
        "trắng tay",
        "thắng lợi",
        "liên tiếp",
        "bình luận",
        "theo dõi",
    }
)


def _strip_edge_punct(token: str) -> str:
    return re.sub(r"^[^\w]+|[^\w]+$", "", token, flags=re.UNICODE)


def _starts_with_upper(token: str) -> bool:
    clean = _strip_edge_punct(token)
    if not clean:
        return False
    ch = clean[0]
    return ch.isalpha() and ch == ch.upper() and ch != ch.lower()


def is_locked_vi_pair(left_word: str, right_word: str) -> bool:
    """Return True when splitting between `left_word` and `right_word` would break a Vietnamese
    compound phrase or a multi-word proper noun (e.g. 'Hàng Đẫy', 'tân binh', 'ngôi đầu').
    """
    # Never glue across explicit punctuation
    if re.search(r"[.,;:?!]$", left_word.strip()):
        return False
    a = _strip_edge_punct(left_word)
    b = _strip_edge_punct(right_word)
    if not a or not b:
        return False
    # 1. Fixed 2-syllable Vietnamese football/editorial compounds
    if f"{a.lower()} {b.lower()}" in VI_LOCKED_COMPOUNDS:
        return True
    # 2. Two consecutive capitalized proper-noun tokens (e.g. Hàng Đẫy, Bắc Ninh, Nam Định, Quang Hải, Leo Artur)
    # Exclude all-caps abbreviations paired with another proper noun only? Actually keeping consecutive
    # proper nouns together (unless left is all-caps acronym like CAHN followed by a lowercase word) works cleanly!
    # Avoid gluing all-caps acronym like "CAHN" to a sentence-unrelated capitalized word? No, if both are Title-Case
    # proper nouns (first char upper, not both all-caps acronyms) keep them together!
    if _starts_with_upper(left_word) and _starts_with_upper(right_word):
        # Don't glue an all-caps acronym (e.g. "CAHN") to an unrelated capitalized token unless both are proper names
        if not (a.isupper() and len(a) >= 2 and not b.isupper()):
            return True
    return False


def _split_balanced_range(
    segment: list[WordTiming],
    *,
    min_words: int = 4,
    max_words: int = 6,
) -> list[list[WordTiming]]:
    """Split a single clause into balanced 4-6 word beats without splitting Vietnamese compounds or proper nouns."""
    n = len(segment)
    if n == 0:
        return []
    if n <= max_words:
        return [segment]

    # Dynamic programming / greedy lookahead to pick clean cut indices inside [pos+min_words .. pos+max_words]
    # minimizing deviation from ideal chunk size and heavily penalizing any cut that breaks a locked pair or leaves 1-word tail.
    num_chunks = math.ceil(n / float(max_words))
    ideal = n / float(num_chunks)

    # DP over positions 0..n
    INF = 1e9
    dp: list[float] = [INF] * (n + 1)
    parent: list[int] = [-1] * (n + 1)
    dp[0] = 0.0

    for i in range(n):
        if dp[i] >= INF:
            continue
        # Allowed chunk lengths: primarily [min_words..max_words], with soft fallback [3, max_words+1] if locked pairs force it
        for step in range(2, max_words + 2):
            j = i + step
            if j > n:
                break
            # Avoid leaving a 1-word orphan tail
            if j < n and (n - j) == 1:
                continue
            cost = abs(step - ideal) * 1.5
            if step < min_words:
                cost += 6.0 if step == min_words - 1 else 18.0
            elif step > max_words:
                cost += 8.0
            # Heavy penalty for cutting inside a locked compound / proper-noun pair
            if j < n and is_locked_vi_pair(segment[j - 1].word, segment[j].word):
                cost += 100.0
            cand = dp[i] + cost
            if cand < dp[j]:
                dp[j] = cand
                parent[j] = i

    if parent[n] != -1:
        bounds: list[tuple[int, int]] = []
        cur = n
        while cur > 0:
            prev = parent[cur]
            bounds.append((prev, cur))
            cur = prev
        bounds.reverse()
        return [segment[a:b] for a, b in bounds]

    # Fallback balanced split
    base, rem = divmod(n, num_chunks)
    out: list[list[WordTiming]] = []
    pos = 0
    for idx in range(num_chunks):
        size = base + (1 if idx < rem else 0)
        out.append(segment[pos : pos + size])
        pos += size
    return out


def chunk_words_punctuation_first(
    words: list[WordTiming],
    *,
    min_words: int = 4,
    max_words: int = 6,
) -> list[list[WordTiming]]:
    """Punctuation-First Subtitle Chunker (protects decimals like 2.75 and scorelines like 4-0).

    1. Hard-splits at sentence terminators (`(?<!\\d)[.?!;]` -> specifically `\\.(?!\\d)|[?!;]`)
       so TWO sentences NEVER appear on the same subtitle line.
    2. Soft-splits at commas `,` / colons `:` inside a sentence, merging tiny comma sub-clauses
       within the SAME sentence when combined length <= `max_words` to avoid 1-word orphans.
    3. Splits long clauses into balanced 4-6 word chunks.
    """
    if not words:
        return []

    # Step 1: Hard split into sentences (never merge across sentence boundaries)
    sentences: list[list[WordTiming]] = []
    cur_sent: list[WordTiming] = []
    for w in words:
        cur_sent.append(w)
        if HARD_SENTENCE_END_RE.search(w.word):
            sentences.append(cur_sent)
            cur_sent = []
    if cur_sent:
        sentences.append(cur_sent)

    all_chunks: list[list[WordTiming]] = []
    for sent in sentences:
        # Step 2: Split sentence on comma/colon boundaries
        clauses: list[list[WordTiming]] = []
        cur_clause: list[WordTiming] = []
        for w in sent:
            cur_clause.append(w)
            if CLAUSE_COMMA_END_RE.search(w.word):
                clauses.append(cur_clause)
                cur_clause = []
        if cur_clause:
            clauses.append(cur_clause)

        # Merge tiny (< min_words) comma clauses within the SAME sentence if combined <= max_words
        merged_clauses: list[list[WordTiming]] = []
        for cl in clauses:
            if merged_clauses and (len(cl) < min_words or len(merged_clauses[-1]) < min_words):
                if len(merged_clauses[-1]) + len(cl) <= max_words:
                    merged_clauses[-1] = [*merged_clauses[-1], *cl]
                    continue
            merged_clauses.append(cl)

        # Step 3: Balance each clause into 4-6 word beats (no 1-word orphans, no broken VI compounds)
        sent_chunks: list[list[WordTiming]] = []
        for cl in merged_clauses:
            sent_chunks.extend(_split_balanced_range(cl, min_words=min_words, max_words=max_words))

        # Safety: if the last chunk inside this sentence still has 1 word, rebalance with previous chunk in same sentence
        if len(sent_chunks) >= 2 and len(sent_chunks[-1]) == 1:
            combined = [*sent_chunks[-2], *sent_chunks[-1]]
            sent_chunks[-2:] = _split_balanced_range(combined, min_words=min_words, max_words=max_words)

        all_chunks.extend(sent_chunks)

    return all_chunks


def _mock_align(wav_path: Path, text: str) -> AlignmentDocument:
    duration = round(_wav_duration_sec(wav_path), 3)
    # Leave 0.30s margin at end to mirror apad=0.35s tail pad
    speech_dur = max(0.2, duration - 0.30) if duration > 0.6 else duration
    tokens = tokenize_script_text(text) or ["audio"]
    step = speech_dur / len(tokens)
    words: list[WordTiming] = []
    for idx, tok in enumerate(tokens):
        start = round(idx * step, 3)
        end = round(min(speech_dur, (idx + 1) * step), 3)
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
    dur = round(_wav_duration_sec(wav_path), 3)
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
    """Produce word-level alignment.json mapped onto 100% verbatim script_text tokens."""
    engine = (engine_override or get_env("WHISPER_ENGINE", "faster-whisper")).strip().lower()
    model_name = get_env("WHISPER_MODEL", "large-v3-turbo")
    device = get_env("WHISPER_DEVICE", "cpu")
    actual_wav_dur = round(_wav_duration_sec(wav_path), 3)

    if engine == "mock":
        doc = _mock_align(wav_path, script_text)
    elif engine == "faster-whisper":
        raw_doc = _align_faster_whisper(wav_path, model_name, device, language)
        mapped = map_whisper_timings_to_script(raw_doc.words, script_text, total_duration=raw_doc.duration_sec)
        doc = AlignmentDocument(duration_sec=round(max(actual_wav_dur, mapped[-1].end), 3), words=mapped)
    elif engine == "whisperx":
        raw_doc = _align_whisperx(wav_path, model_name, device, language)
        mapped = map_whisper_timings_to_script(raw_doc.words, script_text, total_duration=raw_doc.duration_sec)
        doc = AlignmentDocument(duration_sec=round(max(actual_wav_dur, mapped[-1].end), 3), words=mapped)
    elif engine == "cli":
        raw_doc = _align_cli(wav_path, output_alignment_json, model_name, language, cmd_template=whisper_cmd_override)
        mapped = map_whisper_timings_to_script(raw_doc.words, script_text, total_duration=raw_doc.duration_sec)
        doc = AlignmentDocument(duration_sec=round(max(actual_wav_dur, mapped[-1].end), 3), words=mapped)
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
    *,
    min_words: int = 4,
    max_words: int | None = None,
) -> Path:
    """Export punctuation-first .srt subtitles (channel-configured word count, 0 merged sentences, tail locked)."""
    output_srt.parent.mkdir(parents=True, exist_ok=True)
    hi = max_words if max_words is not None else max(4, min(6, words_per_cue))
    lo = max(2, min(min_words, hi))
    chunks = chunk_words_punctuation_first(alignment.words, min_words=lo, max_words=hi)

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
