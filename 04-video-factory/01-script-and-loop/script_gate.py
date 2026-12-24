#!/usr/bin/env python3
"""Stage 1: Automated Script & Seamless Loop Quality Gate (0 token).

Directly invokes the official youtube-agent-skill CLI tools:
- skills/yt-script/hookscore.py --json
- skills/yt-package/title.py --json

Validates script.json against ScriptDocument (Pydantic v2), supports `hook_en_gloss`
for Vietnamese scripts, checks `spoken_keyword_in_first_10s`, enforces 2-way Seamless Loop
rules for 9:16 videos, and writes script_gate_report.json.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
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


def run_title_lint(title: str, thumb: str | None = None) -> dict[str, Any]:
    args = ["--title", title, "--json"]
    if thumb and thumb.strip():
        args.extend(["--thumb", thumb.strip()])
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


def evaluate_script(
    script_path: Path,
    *,
    output_report_path: Path | None = None,
    min_hook_score: float = 55.0,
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
        title_res = run_title_lint(script.title.strip(), script.thumbnail_text.strip() or None)
        for issue_code, issue_msg in title_res.get("issues", []):
            if issue_code in {"duplicate", "thumb-length", "length", "shouting"}:
                reasons.append(f"title.py [{issue_code}]: {issue_msg}")

    # 4. Seamless Loop 2-way check (mandatory for 9:16)
    loop_res = check_seamless_loop(script)
    if not loop_res["passed"]:
        reasons.extend(loop_res["issues"])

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
        "warnings": warnings,
        "reasons": reasons,
    }

    target_report = output_report_path or (script_path.parent / "script_gate_report.json")
    target_report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 1 Script & Seamless Loop Gate.")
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
