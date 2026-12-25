#!/usr/bin/env python3
"""Deterministic Choreography Validator for `dong_ta` episodes (0-token CLI gate).

Enforces:
1. Valid `theme_id` (1 of 4 themes) and `cover_variant` (1 of 3 cover layouts).
2. Beat 1 uses `poll_shatter` (with `pivot_word` present in Beat 1 text) and Beat 5 uses `verdict_stamp`.
3. Beats 2-4 use 3 STRICTLY DISTINCT proof `motion_primitive`s from the 6 proof primitives.
4. No exact repeat of `(theme_id + 3 proof primitives + cover_variant)` vs the latest entry in
   `_runtime/episodes/dong_ta/choreography_history.json` (excluding re-runs of the same `episode_id`).
5. Every primitive has its required structured data fields (`formation`, `missing_positions`,
   `battery_end_pct`, `sparkline_points`, `poll_pct`, `streak_items`, etc.).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_HISTORY_PATH = PROJECT_ROOT / "_runtime" / "episodes" / "dong_ta" / "choreography_history.json"

VALID_THEMES = frozenset({"emerald_editorial", "telemetry_alert", "tactical_cyber", "tempo_heat", "editorial_print"})
VALID_COVERS = frozenset({"split_slash", "pitch_spotlight", "stat_poster", "editorial_print"})
HUMAN_EDITOR_PRIMITIVES = frozenset({"raw_action", "freeze_annotate", "paper_stat", "editorial_outro"})
PROOF_PRIMITIVES = frozenset(
    {
        "pitch_fracture",
        "stamina_drain",
        "counter_arrows",
        "momentum_sparkline",
        "odometer_stat",
        "form_radar",
    }
)


def _validate_primitive_payload(primitive: str, data: dict[str, Any], scene_id: str, scene_text: str) -> list[str]:
    issues: list[str] = []
    if primitive == "poll_shatter":
        pct = data.get("poll_pct")
        if not isinstance(pct, (int, float)) or not (50 <= float(pct) <= 99):
            issues.append(f"{scene_id} (poll_shatter): 'poll_pct' must be a number in [50, 99].")
        if not str(data.get("crowd_text") or "").strip():
            issues.append(f"{scene_id} (poll_shatter): missing 'crowd_text'.")
        pivot = str(data.get("pivot_word") or "").strip()
        if not pivot:
            issues.append(f"{scene_id} (poll_shatter): missing 'pivot_word'.")
        elif pivot.lower() not in scene_text.lower():
            issues.append(f"{scene_id} (poll_shatter): pivot_word '{pivot}' not found in Beat 1 text.")

    elif primitive == "pitch_fracture":
        if not str(data.get("formation") or "").strip():
            issues.append(f"{scene_id} (pitch_fracture): missing 'formation' (e.g. '3-5-2').")
        missing = data.get("missing_positions")
        if not isinstance(missing, list) or len(missing) < 1:
            issues.append(f"{scene_id} (pitch_fracture): 'missing_positions' must contain >= 1 player node.")
        else:
            for idx, node in enumerate(missing):
                if not isinstance(node, dict) or not str(node.get("label") or "").strip():
                    issues.append(f"{scene_id} (pitch_fracture): missing_positions[{idx}] requires 'label'.")
                if not isinstance(node.get("x"), (int, float)) or not isinstance(node.get("y"), (int, float)):
                    issues.append(f"{scene_id} (pitch_fracture): missing_positions[{idx}] requires numeric 'x' and 'y'.")

    elif primitive == "stamina_drain":
        end_pct = data.get("battery_end_pct")
        start_pct = data.get("battery_start_pct", 100)
        if not isinstance(end_pct, (int, float)) or not (5 <= float(end_pct) <= 90):
            issues.append(f"{scene_id} (stamina_drain): 'battery_end_pct' must be in [5, 90].")
        elif isinstance(start_pct, (int, float)) and float(end_pct) >= float(start_pct):
            issues.append(f"{scene_id} (stamina_drain): 'battery_end_pct' must be < 'battery_start_pct'.")
        if not str(data.get("metric_label") or data.get("hours_rest") or "").strip():
            issues.append(f"{scene_id} (stamina_drain): missing 'metric_label' or 'hours_rest'.")

    elif primitive == "counter_arrows":
        if not str(data.get("attack_team") or data.get("headline") or "").strip():
            issues.append(f"{scene_id} (counter_arrows): missing 'attack_team' or 'headline'.")
        arrows = data.get("arrows_count", 3)
        if not isinstance(arrows, int) or not (2 <= arrows <= 4):
            issues.append(f"{scene_id} (counter_arrows): 'arrows_count' must be int in [2, 4].")

    elif primitive == "momentum_sparkline":
        pts = data.get("sparkline_points")
        if not isinstance(pts, list) or len(pts) < 4 or not all(isinstance(v, (int, float)) for v in pts):
            issues.append(f"{scene_id} (momentum_sparkline): 'sparkline_points' must be list of >= 4 numbers.")
        if not str(data.get("end_label") or "").strip():
            issues.append(f"{scene_id} (momentum_sparkline): missing 'end_label'.")

    elif primitive == "odometer_stat":
        if not isinstance(data.get("stat_value"), (int, float)):
            issues.append(f"{scene_id} (odometer_stat): missing numeric 'stat_value'.")
        if not str(data.get("highlight_phrase") or data.get("headline") or "").strip():
            issues.append(f"{scene_id} (odometer_stat): missing 'highlight_phrase' or 'headline'.")

    elif primitive == "form_radar":
        pie_pct = data.get("pie_pct")
        if not isinstance(pie_pct, (int, float)) or not (5 <= float(pie_pct) <= 100):
            issues.append(f"{scene_id} (form_radar): 'pie_pct' must be a number in [5, 100].")
        streak = data.get("streak_items")
        if not isinstance(streak, list) or len(streak) < 4 or not all(str(x).upper() in {"W", "D", "L"} for x in streak):
            issues.append(f"{scene_id} (form_radar): 'streak_items' must have >= 4 values in W/D/L.")

    elif primitive == "verdict_stamp":
        if not str(data.get("badge") or "").strip():
            issues.append(f"{scene_id} (verdict_stamp): missing 'badge'.")
        if not str(data.get("question_cta") or "").strip():
            issues.append(f"{scene_id} (verdict_stamp): missing 'question_cta'.")

    return issues


def validate_choreography(
    script_data: dict[str, Any],
    *,
    history_path: Path = DEFAULT_HISTORY_PATH,
) -> dict[str, Any]:
    issues: list[str] = []
    episode_id = str(script_data.get("episode_id") or "")
    payload = script_data.get("channel_payload") or {}
    if not isinstance(payload, dict):
        return {"status": "FAILED", "issues": ["Missing or invalid 'channel_payload' object."]}

    theme_id = str(payload.get("theme_id") or "").strip()
    cover_variant = str(payload.get("cover_variant") or "").strip()
    style_mode = str(payload.get("style_mode") or "").strip()

    if theme_id not in VALID_THEMES:
        issues.append(f"Invalid theme_id '{theme_id}'. Valid: {sorted(VALID_THEMES)}")
    if cover_variant not in VALID_COVERS:
        issues.append(f"Invalid cover_variant '{cover_variant}'. Valid: {sorted(VALID_COVERS)}")

    scenes = script_data.get("scenes") or []

    # Human-Editor Mode (v3.0): 8-12 fast cuts with >=40% unobstructed `raw_action`, `freeze_annotate`, and `paper_stat`
    if style_mode == "human_editor":
        if not (6 <= len(scenes) <= 14):
            issues.append(f"dong_ta human_editor mode requires 6-14 fast cuts (got {len(scenes)}).")
        primitives: list[str] = []
        for idx, sc in enumerate(scenes):
            sid = str(sc.get("id") or f"s{idx + 1:02d}")
            dd = sc.get("display_data") or {}
            prim = str(dd.get("motion_primitive") or "").strip()
            primitives.append(prim)
            if prim not in HUMAN_EDITOR_PRIMITIVES:
                issues.append(f"{sid}: invalid human_editor primitive '{prim}'. Valid: {sorted(HUMAN_EDITOR_PRIMITIVES)}")
            if prim == "paper_stat" and not str(dd.get("big_stat") or "").strip():
                issues.append(f"{sid} (paper_stat): missing 'big_stat'.")
            if prim == "freeze_annotate" and not str(dd.get("callout_label") or "").strip():
                issues.append(f"{sid} (freeze_annotate): missing 'callout_label'.")
        raw_ratio = primitives.count("raw_action") / max(1, len(primitives))
        if raw_ratio < 0.35:
            issues.append(f"Human-editor breathing room FAIL: raw_action ratio {raw_ratio:.0%} < 35% (avoid constant card clutter).")
        if "paper_stat" not in primitives:
            issues.append("Human-editor contrast FAIL: require at least 1 'paper_stat' light editorial break.")
        if "freeze_annotate" not in primitives:
            issues.append("Human-editor tactical FAIL: require at least 1 'freeze_annotate' on-pitch chalk frame.")
        return {
            "status": "PASSED" if not issues else "FAILED",
            "episode_id": episode_id,
            "signature": {
                "style_mode": "human_editor",
                "theme_id": theme_id,
                "cover_variant": cover_variant,
                "proof_primitives": sorted(set(primitives)),
            },
            "primitives": primitives,
            "issues": issues,
        }

    if len(scenes) != 5:
        issues.append(f"dong_ta requires exactly 5 beats (got {len(scenes)}).")
        return {
            "status": "FAILED",
            "theme_id": theme_id,
            "cover_variant": cover_variant,
            "primitives": [],
            "issues": issues,
        }

    primitives: list[str] = []
    for idx, sc in enumerate(scenes):
        sid = str(sc.get("id") or f"s0{idx + 1}")
        dd = sc.get("display_data") or {}
        if not isinstance(dd, dict):
            issues.append(f"{sid}: missing 'display_data' object.")
            primitives.append("")
            continue
        prim = str(dd.get("motion_primitive") or "").strip()
        primitives.append(prim)
        if idx == 0 and prim != "poll_shatter":
            issues.append(f"{sid} (Beat 1) must use motion_primitive='poll_shatter' (got '{prim}').")
        elif idx in (1, 2, 3) and prim not in PROOF_PRIMITIVES:
            issues.append(f"{sid} (Beat {idx + 1}) must use a proof primitive from {sorted(PROOF_PRIMITIVES)} (got '{prim}').")
        elif idx == 4 and prim != "verdict_stamp":
            issues.append(f"{sid} (Beat 5) must use motion_primitive='verdict_stamp' (got '{prim}').")
        else:
            issues.extend(_validate_primitive_payload(prim, dd, sid, str(sc.get("text") or "")))

    proof_prims = primitives[1:4]
    if len(set(proof_prims)) != 3:
        issues.append(f"Beats 2-4 must use 3 DISTINCT motion_primitives (got {proof_prims}).")

    # Anti-repetition check against last DIFFERENT episode in choreography_history.json
    signature = {
        "theme_id": theme_id,
        "proof_primitives": proof_prims,
        "cover_variant": cover_variant,
    }
    if history_path.is_file():
        try:
            hist = json.loads(history_path.read_text(encoding="utf-8"))
            entries = hist if isinstance(hist, list) else hist.get("episodes", [])
            other_entries = [e for e in entries if isinstance(e, dict) and str(e.get("episode_id") or "") != episode_id]
            if other_entries:
                last = other_entries[-1]
                same_theme = last.get("theme_id") == theme_id
                same_cover = last.get("cover_variant") == cover_variant
                same_proofs = list(last.get("proof_primitives") or []) == proof_prims
                if same_theme and same_cover and same_proofs:
                    issues.append(
                        f"Choreography repetition violation: matches previous episode '{last.get('episode_id')}' "
                        f"with identical (theme={theme_id}, proofs={proof_prims}, cover={cover_variant})."
                    )
        except Exception as exc:
            issues.append(f"Failed to parse choreography history {history_path}: {exc}")

    return {
        "status": "PASSED" if not issues else "FAILED",
        "episode_id": episode_id,
        "signature": signature,
        "primitives": primitives,
        "issues": issues,
    }


def record_choreography_history(
    script_data: dict[str, Any],
    *,
    history_path: Path = DEFAULT_HISTORY_PATH,
) -> Path:
    """Append or update episode choreography entry in `choreography_history.json`."""
    payload = script_data.get("channel_payload") or {}
    scenes = script_data.get("scenes") or []
    proof_prims = [str((sc.get("display_data") or {}).get("motion_primitive") or "") for sc in scenes[1:4]]
    entry = {
        "episode_id": str(script_data.get("episode_id") or ""),
        "title": str(script_data.get("title") or ""),
        "theme_id": str(payload.get("theme_id") or ""),
        "cover_variant": str(payload.get("cover_variant") or ""),
        "proof_primitives": proof_prims,
    }
    history_path.parent.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    if history_path.is_file():
        try:
            raw = json.loads(history_path.read_text(encoding="utf-8"))
            entries = raw if isinstance(raw, list) else list(raw.get("episodes", []))
        except Exception:
            entries = []
    entries = [e for e in entries if str(e.get("episode_id") or "") != entry["episode_id"]]
    entries.append(entry)
    history_path.write_text(json.dumps({"episodes": entries}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return history_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate dong_ta motion choreography.")
    parser.add_argument("--script", type=Path, required=True, help="Path to episode script.json")
    parser.add_argument("--history", type=Path, default=DEFAULT_HISTORY_PATH, help="Choreography history JSON")
    parser.add_argument("--record", action="store_true", help="Record passing choreography into history")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    args = parser.parse_args(argv)

    script_data = json.loads(args.script.resolve().read_text(encoding="utf-8"))
    report = validate_choreography(script_data, history_path=args.history.resolve())
    if report["status"] == "PASSED" and args.record:
        record_choreography_history(script_data, history_path=args.history.resolve())

    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"[validate_choreography] {report['status']} primitives={report.get('primitives')}")
        for iss in report["issues"]:
            print(f"  - {iss}")
    return 0 if report["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
