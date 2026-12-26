#!/usr/bin/env python3
"""Zero-token 4-Lines Script & Policy Validator for channel `hoang` (Hoang)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_LINES = ("gk", "def", "mid", "fwd")
VALID_WINNERS = {"home", "away", "draw"}
SCORE_RE = re.compile(r"^\s*(\d+)\s*[-–:]\s*(\d+)\s*$")
PHONETIC_LEAK_RE = re.compile(
    r"\b(?:in-tơ|la-di-ô|ác-xê-nan|chen-xi|át-tơn\s+vi-la|pa-lét|xê-ri\s+a|chan-ha-nô-glu)\b",
    re.IGNORECASE | re.UNICODE,
)


def validate_hoang_script(script: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    scenes = script.get("scenes") or []
    if not isinstance(scenes, list) or len(scenes) < 6:
        return {
            "status": "FAILED",
            "issues": [f"Hoang episode requires at least 6 scenes (recommended 8: hook, action, 4 duels, action, verdict); got {len(scenes)}."],
        }

    # 1. Check dedicated cover & <= 3 words thumbnail text
    thumb = str(script.get("thumbnail_text") or "").strip()
    thumb_words = re.findall(r"\S+", thumb)
    if not thumb:
        issues.append("Missing thumbnail_text for HoangCover.")
    elif len(thumb_words) > 3:
        issues.append(f"thumbnail_text '{thumb}' has {len(thumb_words)} words (max 3 words for feed readability / title.py).")

    cover_data = script.get("cover_data") or {}
    if not isinstance(cover_data, dict) or not cover_data.get("home_team") or not cover_data.get("away_team"):
        issues.append("cover_data must specify home_team and away_team for HoangMain & HoangCover.")

    # 2. Check hook_en_gloss presence for accurate hookscore.py scoring
    if not str(script.get("hook_en_gloss") or "").strip():
        issues.append("Missing hook_en_gloss (required so official hookscore.py evaluates Vietnamese hooks accurately).")

    # 3. Validate 4 lines (`gk`, `def`, `mid`, `fwd`) and verdict scene
    found_lines: list[str] = []
    home_pts = 0
    away_pts = 0
    verdict_dd: dict[str, Any] | None = None
    action_count = 0

    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id") or "")
        dd = sc.get("display_data") or {}
        ctype = str(dd.get("card_type") or "").strip().lower()

        if sc.get("visual_mode") == "action" or ctype == "raw_action":
            action_count += 1

        if ctype == "hoang_duel":
            lk = str(dd.get("line_key") or "").strip().lower()
            winner = str(dd.get("winner") or "").strip().lower()
            if lk not in REQUIRED_LINES:
                issues.append(f"Scene '{sid}' hoang_duel has invalid line_key={lk!r} (must be one of {REQUIRED_LINES}).")
            else:
                found_lines.append(lk)
            if winner not in VALID_WINNERS:
                issues.append(f"Scene '{sid}' hoang_duel has invalid winner={winner!r} (must be home|away|draw).")
            elif winner == "home":
                home_pts += 1
            elif winner == "away":
                away_pts += 1
            if not str(dd.get("home_player") or "").strip() or not str(dd.get("away_player") or "").strip():
                issues.append(f"Scene '{sid}' hoang_duel must name both home_player and away_player.")

        if ctype == "hoang_verdict" or sc.get("is_verdict"):
            verdict_dd = dd

    missing_lines = [lk for lk in REQUIRED_LINES if lk not in found_lines]
    if missing_lines:
        issues.append(f"Missing required 4-line duel scene(s): {', '.join(missing_lines)}.")
    if len(found_lines) != len(set(found_lines)):
        issues.append(f"Duplicate line_key in hoang_duel scenes: {found_lines}.")
    if action_count < 1:
        issues.append("Include at least 1 unobstructed 'action' (`raw_action`) breathing scene to preserve >=75% live footage feel.")

    # 4. Validate verdict scene: predicted_score, discreet pick_angle, debate question_cta, and logical consistency
    if not verdict_dd:
        issues.append("Missing final verdict scene (`card_type: 'hoang_verdict'` with `is_verdict: true`).")
    else:
        score_str = str(verdict_dd.get("predicted_score") or "").strip()
        m = SCORE_RE.match(score_str)
        if not m:
            issues.append(f"Verdict predicted_score {score_str!r} must match 'X - Y' format (e.g. '2 - 2', '1 - 2').")
        else:
            gh, ga = int(m.group(1)), int(m.group(2))
            if home_pts - away_pts >= 3 and gh < ga:
                issues.append(
                    f"Scoreline {gh}-{ga} contradicts lopsided 4-line points (home {home_pts} - {away_pts} away)."
                )
            if away_pts - home_pts >= 3 and ga < gh:
                issues.append(
                    f"Scoreline {gh}-{ga} contradicts lopsided 4-line points (home {home_pts} - {away_pts} away)."
                )
        if not str(verdict_dd.get("pick_angle") or "").strip():
            issues.append("Verdict missing discreet policy-safe `pick_angle` (cửa sáng thế trận).")
        q_cta = str(verdict_dd.get("question_cta") or "").strip()
        if not q_cta or "?" not in q_cta:
            issues.append("Verdict `question_cta` must contain a short debate question (`?`) to drive FB Reels comments.")

    # 5. Guard against TTS phonetic leakage and misspelled brand name "Hoàng"
    raw_dump = json.dumps(script, ensure_ascii=False)
    phon_hit = PHONETIC_LEAK_RE.search(raw_dump)
    if phon_hit:
        issues.append(f"TTS phonetic spelling '{phon_hit.group(0)}' leaked into script.json (keep standard spelling; use pronunciation-map.json).")

    if not str(script.get("pinned_comment") or "").strip():
        issues.append("Missing `pinned_comment` for Facebook Reels engagement & raw SEO.")

    return {
        "status": "PASSED" if not issues else "FAILED",
        "lines_found": found_lines,
        "line_score": {"home": home_pts, "away": away_pts},
        "action_scenes": action_count,
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a Hoang 4-Lines 1v1 script.json.")
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    data = json.loads(args.script.read_text(encoding="utf-8"))
    res = validate_hoang_script(data)
    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[validate_hoang_script] {res['status']} (lines={res.get('lines_found')}, issues={len(res['issues'])})")
        for msg in res["issues"]:
            print(f"  - {msg}")
    return 0 if res["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
