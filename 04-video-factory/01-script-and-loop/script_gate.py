#!/usr/bin/env python3
"""Stage 1: Automated Script, Anti-News Style & Policy Quality Gate (0-token Hard Linter).

Directly invokes the official youtube-agent-skill CLI tools:
- skills/yt-script/hookscore.py --json
- skills/yt-package/title.py --json

Validates script.json against ScriptDocument (Pydantic v2), enforces channel policy
banned_words (including hardcoded football policy protection), blocks newspaper/Wikipedia
style recitals and dangling Vietnamese conjunction endings that cause TTS tail clipping,
checks `spoken_keyword_in_first_10s`, enforces 2-way Seamless Loop rules for 9:16 videos,
and writes `script_gate_report.json`.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
YT_SKILL_DIR = PROJECT_ROOT / "01-skills-and-governance" / "skills-official" / "youtube-agent-skill"
HOOKSCORE_PY = YT_SKILL_DIR / "skills" / "yt-script" / "hookscore.py"
TITLE_PY = YT_SKILL_DIR / "skills" / "yt-package" / "title.py"

if str(SCHEMAS_DIR) not in sys.path:
    sys.path.insert(0, str(SCHEMAS_DIR))

from models import ScriptDocument  # noqa: E402

BANNED_OPENING_PREFIXES = (
    "và ",
    "nhưng ",
    "thế nên",
    "vì vậy",
    "do đó",
    "nên là",
    "and ",
    "but ",
    "so ",
    "therefore",
    "that's why",
)

BANNED_CLOSING_PHRASES = (
    "cảm ơn các bạn đã xem",
    "hẹn gặp lại",
    "thanks for watching",
    "subscribe for more",
)

FOOTBALL_POLICY_BANNED_WORDS = (
    "kèo",
    "nhà cái",
    "tài xỉu",
    "handicap",
    "chấp",
    "kèo chấp",
    "bóng rung",
    "cá độ",
    "xuống tiền",
    "tất tay",
)

DANGLING_VI_END_WORDS = {
    "khi",
    "vì",
    "nên",
    "nhưng",
    "mà",
    "để",
    "nếu",
    "bởi",
}

NEWS_TIME_DATE_RE = re.compile(
    r"(?:lúc\s+)?\d{1,2}\s*(?:h|giờ)\s*\d{0,2}\s*ngày\s+\d{1,2}/\d{1,2}",
    re.IGNORECASE | re.UNICODE,
)
POINTS_RECITAL_RE = re.compile(r"\b\d+\s*điểm\b", re.IGNORECASE | re.UNICODE)


def _run_official_tool(script_path: Path, args: list[str]) -> Any:
    if not script_path.is_file():
        raise FileNotFoundError(f"Official skill tool not found: {script_path}")
    proc = subprocess.run(
        [sys.executable, str(script_path), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"{script_path.name} failed (rc={proc.returncode}): {err}")
    return json.loads(proc.stdout)


def run_hookscore(hook_text: str) -> dict[str, Any]:
    rows = _run_official_tool(HOOKSCORE_PY, ["--hook", hook_text, "--json"])
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("hookscore.py returned empty result")
    return rows[0]


def _fold_ascii_for_title_lint(text: str) -> str:
    """Fold Vietnamese diacritics to ASCII so title.py's [a-z0-9']+ regex counts words accurately."""
    replaced = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFKD", replaced)
    return nfd.encode("ascii", "ignore").decode("ascii")


def run_title_lint(title: str, thumb: str | None = None, *, language: str = "en") -> dict[str, Any]:
    lint_title = _fold_ascii_for_title_lint(title) if language.startswith("vi") else title
    lint_thumb = _fold_ascii_for_title_lint(thumb) if (thumb and language.startswith("vi")) else thumb
    args = ["--title", lint_title, "--json"]
    if lint_thumb and lint_thumb.strip():
        args.extend(["--thumb", lint_thumb.strip()])
    rows = _run_official_tool(TITLE_PY, args)
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("title.py returned empty result")
    return rows[0]


def check_seamless_loop(script: ScriptDocument) -> dict[str, Any]:
    """Check 2-way Seamless Loop rules (mandatory when aspect_ratio == '9:16')."""
    if script.aspect_ratio != "9:16":
        return {"applicable": False, "passed": True, "issues": []}

    issues: list[str] = []
    first_text = script.scenes[0].text.strip()
    last_text = script.scenes[-1].text.strip()
    first_lower = first_text.lower()
    last_lower = last_text.lower()

    for prefix in BANNED_OPENING_PREFIXES:
        if first_lower.startswith(prefix):
            issues.append(
                f"Opening line starts with dependent connector '{prefix.strip()}': must stand alone."
            )
            break

    word_count = len(re.findall(r"\S+", first_text))
    if word_count < 4:
        issues.append(f"Opening line too short ({word_count} words; minimum 4 words required).")

    for phrase in BANNED_CLOSING_PHRASES:
        if phrase in last_lower:
            issues.append(
                f"Closing line contains traditional outro '{phrase}' which breaks the 9:16 seamless loop."
            )

    return {"applicable": True, "passed": len(issues) == 0, "issues": issues}


def check_anti_news_and_dangling_ending(script: ScriptDocument) -> dict[str, Any]:
    """0-token Hard Linter blocking newspaper/Wikipedia style recitals and dangling TTS endings."""
    issues: list[str] = []
    full_narration = " ".join(scene.text.strip() for scene in script.scenes)

    # 1. Block newspaper full time+date announcement (e.g. "lúc 19h15 ngày 25/12")
    time_hit = NEWS_TIME_DATE_RE.search(full_narration)
    if time_hit:
        issues.append(
            f"Anti-news violation: found full kickoff timestamp recital '{time_hit.group(0)}' in narration."
        )

    # 2. Block dry consecutive standings points listing for > 2 teams (e.g. 3+ teams in a row)
    # Check per-scene and across adjacent 2-scene windows for >= 3 distinct "<N> điểm" standings entries
    for idx in range(len(script.scenes)):
        window_text = " ".join(s.text.strip() for s in script.scenes[idx : idx + 2])
        pts_hits = POINTS_RECITAL_RE.findall(window_text)
        # Exclude verdict phrases like "3 điểm" when checking standings recital (>= 10 points or >= 3 mentions)
        standings_pts = [
            m for m in pts_hits
            if int(re.search(r"\d+", m).group(0)) >= 4  # type: ignore[union-attr]
        ]
        if len(standings_pts) > 2:
            issues.append(
                f"Anti-news violation: dry standings recital lists {len(standings_pts)} teams consecutively "
                f"around scene '{script.scenes[idx].id}' (max 2 teams allowed)."
            )
            break

    # 3. Block dangling conjunction/preposition at the very end of the final scene (causes TTS cutoff)
    last_text = script.scenes[-1].text.strip()
    cleaned_last = re.sub(r"[^\w\s]+$", "", last_text, flags=re.UNICODE).strip()
    last_tokens = re.findall(r"\S+", cleaned_last)
    if last_tokens:
        tail_word = last_tokens[-1].lower()
        if tail_word in DANGLING_VI_END_WORDS:
            issues.append(
                f"Dangling ending violation: final narration ends on hanging word '{tail_word}', "
                "which causes unnatural TTS cutoff. End on a complete grammatical thought."
            )

    return {"passed": len(issues) == 0, "issues": issues}


def load_channel_banned_words(channel_id: str, project_root: Path = PROJECT_ROOT) -> list[str]:
    channels_dir = project_root / "01-skills-and-governance" / "channels"
    candidate = channels_dir / channel_id / "seo-template.json"
    if not candidate.is_file():
        candidate = channels_dir / "_template" / "seo-template.json"
    words: list[str] = []
    if candidate.is_file():
        data = json.loads(candidate.read_text(encoding="utf-8"))
        raw = data.get("banned_words") or []
        words.extend(str(w).strip() for w in raw if str(w).strip())
    if channel_id == "football_reels_vi":
        for pw in FOOTBALL_POLICY_BANNED_WORDS:
            if pw not in words:
                words.append(pw)
    return words


def check_banned_words(
    script: ScriptDocument,
    *,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Check title, thumbnail_text, caption_body, pinned_comment, and all scenes against banned_words."""
    banned = load_channel_banned_words(script.channel_id, project_root=project_root)
    if not banned:
        return {"checked_count": 0, "passed": True, "matches": []}

    fields: list[tuple[str, str]] = [
        ("title", script.title or ""),
        ("thumbnail_text", script.thumbnail_text or ""),
        ("caption_body", script.caption_body or ""),
        ("pinned_comment", script.pinned_comment or ""),
    ]
    for scene in script.scenes:
        fields.append((f"scenes[{scene.id}].text", scene.text or ""))
        if scene.on_screen_text:
            fields.append((f"scenes[{scene.id}].on_screen_text", scene.on_screen_text))

    matches: list[dict[str, str]] = []
    for word in banned:
        pattern = re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", re.IGNORECASE | re.UNICODE)
        for field_name, content in fields:
            if content and pattern.search(content):
                matches.append({"word": word, "field": field_name})

    return {"checked_count": len(banned), "passed": len(matches) == 0, "matches": matches}


def evaluate_script(
    script_path: Path,
    *,
    output_report_path: Path | None = None,
    min_hook_score: float = 55.0,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Validate script.json and run all automated Stage 1 checks."""
    raw = json.loads(script_path.read_text(encoding="utf-8"))
    script = ScriptDocument.model_validate(raw)

    reasons: list[str] = []
    warnings: list[str] = []

    # 1. Hook score via official hookscore.py
    lang = script.language.split("-")[0].lower()
    raw_hook_text = script.scenes[0].text.strip()
    hook_input_source = "scenes[0].text"

    if lang == "vi":
        if script.hook_en_gloss and script.hook_en_gloss.strip():
            hook_input_source = "hook_en_gloss"
            hook_res = run_hookscore(script.hook_en_gloss.strip())
            verdict = float(hook_res.get("verdict", 0))
            if verdict < min_hook_score:
                reasons.append(
                    f"Hook verdict {verdict} on hook_en_gloss ({hook_res.get('band')}) "
                    f"is below threshold {min_hook_score}."
                )
        else:
            hook_res = run_hookscore(raw_hook_text)
            warnings.append(
                "Vietnamese script missing 'hook_en_gloss': hookscore.py uses English regex heuristics, "
                "so threshold gate was downgraded to warning. Add 'hook_en_gloss' for accurate scoring."
            )
    else:
        hook_res = run_hookscore(raw_hook_text)
        verdict = float(hook_res.get("verdict", 0))
        if verdict < min_hook_score:
            reasons.append(
                f"Hook verdict {verdict} ({hook_res.get('band')}) is below threshold {min_hook_score}."
            )

    # 2. Spoken keyword in first 10s SEO check
    if not script.spoken_keyword_in_first_10s:
        reasons.append(
            "SEO check failed: spoken_keyword_in_first_10s is False (primary keyword must be spoken in first 5-10s)."
        )

    # 3. Title + Thumbnail lint via official title.py
    title_res: dict[str, Any] | None = None
    if not script.title.strip():
        reasons.append("Missing video title for title.py packaging lint.")
    else:
        title_res = run_title_lint(
            script.title.strip(),
            script.thumbnail_text.strip() or None,
            language=lang,
        )
        for issue_code, issue_msg in title_res.get("issues", []):
            if issue_code in {"duplicate", "thumb-length", "length", "shouting"}:
                reasons.append(f"title.py [{issue_code}]: {issue_msg}")

    # 4. Seamless Loop 2-way check (mandatory for 9:16)
    loop_res = check_seamless_loop(script)
    if not loop_res["passed"]:
        reasons.extend(loop_res["issues"])

    # 5. Anti-news & dangling ending Hard Linter
    style_res = check_anti_news_and_dangling_ending(script)
    if not style_res["passed"]:
        reasons.extend(style_res["issues"])

    # 6. Channel policy banned_words check
    banned_res = check_banned_words(script, project_root=project_root)
    if not banned_res["passed"]:
        for m in banned_res["matches"]:
            reasons.append(
                f"Policy banned_words violation: found '{m['word']}' in {m['field']}."
            )

    status = "PASSED" if not reasons else "FAILED"
    report = {
        "status": status,
        "episode_id": script.episode_id,
        "channel_id": script.channel_id,
        "language": script.language,
        "aspect_ratio": script.aspect_ratio,
        "min_hook_score": min_hook_score,
        "hook_input_source": hook_input_source,
        "hook_result": hook_res,
        "spoken_keyword_in_first_10s": script.spoken_keyword_in_first_10s,
        "title_lint_result": title_res,
        "loop_check": loop_res,
        "style_linter": style_res,
        "banned_words_check": banned_res,
        "warnings": warnings,
        "reasons": reasons,
    }

    target_report = output_report_path or (script_path.parent / "script_gate_report.json")
    target_report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 1 Script & Hard Style Gate.")
    parser.add_argument("--script", type=Path, required=True, help="Path to script.json")
    parser.add_argument("--out", type=Path, default=None, help="Output path for script_gate_report.json")
    parser.add_argument("--min-hook-score", type=float, default=55.0, help="Minimum hookscore.py verdict (default: 55)")
    args = parser.parse_args(argv)

    report = evaluate_script(
        args.script.resolve(),
        output_report_path=args.out.resolve() if args.out else None,
        min_hook_score=args.min_hook_score,
    )
    print(
        f"[script_gate] {report['status']} (hook={report['hook_result']['verdict']}, "
        f"warnings={len(report['warnings'])}, reasons={len(report['reasons'])})"
    )
    for w in report["warnings"]:
        print(f"  [WARN] {w}")
    for r in report["reasons"]:
        print(f"  [FAIL] {r}")
    return 0 if report["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
