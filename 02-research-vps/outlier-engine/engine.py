"""Outlier Engine inheriting the exact channel-median multiple formula from swipe.py.

Reference: 01-skills-and-governance/skills-official/youtube-agent-skill/skills/yt-viral/swipe.py
- Requires >= 4 videos per channel for a meaningful median (MIN_VIDEOS_FOR_MEDIAN = 4).
- outlier_score = round(views / median(channel_views), 2)
- Adds view_to_sub_ratio and views_per_24h (from view_snapshots).
"""

from __future__ import annotations

import json
import re
import sqlite3
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MIN_VIDEOS_FOR_MEDIAN = 4
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
HOOKS_JSON_PATH = (
    PROJECT_ROOT
    / "01-skills-and-governance"
    / "skills-official"
    / "youtube-agent-skill"
    / "skills"
    / "yt-script"
    / "hooks.json"
)


def _load_hook_formulas() -> list[dict[str, Any]]:
    if HOOKS_JSON_PATH.is_file():
        return json.loads(HOOKS_JSON_PATH.read_text(encoding="utf-8")).get("hooks", [])
    return []


def classify_title_formula(title: str, formulas: list[dict[str, Any]] | None = None) -> str:
    """Match a video title against the 21 formulas in hooks.json (same logic as swipe.py)."""
    table = formulas if formulas is not None else _load_hook_formulas()
    scored: list[tuple[int, str]] = []
    for f in table:
        hits = sum(1 for pattern in f.get("match", []) if re.search(pattern, title, re.I))
        if hits:
            scored.append((hits, str(f.get("name", "Unclassified"))))
    scored.sort(reverse=True)
    return scored[0][1] if scored else "Unclassified"


def compute_channel_median_multiples(
    videos: list[dict[str, Any]],
    min_videos: int = MIN_VIDEOS_FOR_MEDIAN,
) -> tuple[dict[str, float], list[tuple[str, int]]]:
    """Compute outlier_score = views / median(channel_views) per swipe.py rules.

    Channels with fewer than `min_videos` videos are skipped (score 0.0) and reported
    in `skipped_thin_channels`.
    """
    by_channel: dict[str, list[dict[str, Any]]] = {}
    for v in videos:
        by_channel.setdefault(str(v["channel_id"]), []).append(v)

    scores: dict[str, float] = {}
    skipped_thin: list[tuple[str, int]] = []

    for ch_id, vids in by_channel.items():
        if len(vids) < min_videos:
            skipped_thin.append((ch_id, len(vids)))
            for v in vids:
                scores[str(v["video_id"])] = 0.0
            continue
        views_list = [float(v.get("view_count", 0) or 0) for v in vids]
        med = statistics.median(views_list) if views_list else 0.0
        for v in vids:
            vc = float(v.get("view_count", 0) or 0)
            mult = round(vc / med, 2) if med > 0 else 0.0
            scores[str(v["video_id"])] = mult

    return scores, skipped_thin


def compute_view_to_sub_ratio(view_count: int, subscriber_count: int) -> float:
    if subscriber_count <= 0:
        return 0.0
    return round(float(view_count) / float(subscriber_count), 3)


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def compute_views_per_24h(
    snapshots: list[tuple[str, int]],
    fallback_view_count: int = 0,
    published_at: str | None = None,
    now: datetime | None = None,
) -> float:
    """Compute 24h view velocity from (captured_at, view_count) snapshots.

    Compares the latest snapshot against the older snapshot closest to 24 hours
    earlier (requiring at least 15 minutes elapsed). Falls back to total views
    divided by video age in days (clamped >= 1h) when no valid pair exists.
    """
    if len(snapshots) >= 2:
        parsed = [(_parse_iso(ts), int(vc)) for ts, vc in snapshots]
        valid = [(dt, vc) for dt, vc in parsed if dt is not None]
        if len(valid) >= 2:
            valid.sort(key=lambda pair: pair[0])
            t_latest, v_latest = valid[-1]
            # Filter candidates at least 15 minutes (900s) older than latest
            candidates = [
                (dt, vc)
                for dt, vc in valid[:-1]
                if (t_latest - dt).total_seconds() >= 900
            ]
            if candidates:
                # Pick the snapshot whose elapsed time is closest to 24 hours (86400s)
                t_ref, v_ref = min(
                    candidates,
                    key=lambda pair: abs((t_latest - pair[0]).total_seconds() - 86400.0),
                )
                elapsed_hours = (t_latest - t_ref).total_seconds() / 3600.0
                delta_views = max(0, v_latest - v_ref)
                return round((delta_views / elapsed_hours) * 24.0, 2)

    pub_dt = _parse_iso(published_at)
    if pub_dt is not None and fallback_view_count > 0:
        ref_now = now or datetime.now(timezone.utc)
        age_hours = max(1.0, (ref_now - pub_dt).total_seconds() / 3600.0)
        return round((float(fallback_view_count) / age_hours) * 24.0, 2)

    return 0.0


def recalculate_all_outliers(conn: sqlite3.Connection) -> dict[str, Any]:
    """Recalculate outlier_score and views_per_24h for all videos in SQLite."""
    video_rows = conn.execute(
        "SELECT video_id, channel_id, view_count, published_at FROM videos"
    ).fetchall()
    videos = [dict(r) for r in video_rows]
    if not videos:
        return {"videos_scored": 0, "skipped_thin_channels": []}

    scores, skipped_thin = compute_channel_median_multiples(videos)

    snap_rows = conn.execute(
        "SELECT video_id, captured_at, view_count FROM view_snapshots ORDER BY captured_at ASC"
    ).fetchall()
    snaps_by_video: dict[str, list[tuple[str, int]]] = {}
    for sr in snap_rows:
        snaps_by_video.setdefault(str(sr["video_id"]), []).append(
            (str(sr["captured_at"]), int(sr["view_count"]))
        )

    for v in videos:
        vid = str(v["video_id"])
        score = scores.get(vid, 0.0)
        v24 = compute_views_per_24h(
            snaps_by_video.get(vid, []),
            fallback_view_count=int(v["view_count"] or 0),
            published_at=v.get("published_at"),
        )
        conn.execute(
            "UPDATE videos SET outlier_score = ?, views_per_24h = ? WHERE video_id = ?",
            (score, v24, vid),
        )

    conn.commit()
    return {
        "videos_scored": len(videos),
        "skipped_thin_channels": skipped_thin,
    }
