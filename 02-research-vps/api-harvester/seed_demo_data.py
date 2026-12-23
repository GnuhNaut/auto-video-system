#!/usr/bin/env python3
"""Seed clean demo data into local SQLite DB so Dashboard & Home-IP Worker can be tested without YouTube API keys."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RESEARCH_ROOT = Path(__file__).resolve().parent.parent
for sub in ("database", "outlier-engine"):
    p = str(RESEARCH_ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from db import get_connection, init_db, utc_now_iso  # noqa: E402
from engine import recalculate_all_outliers  # noqa: E402


def seed_demo(db_path: str | Path | None = None) -> dict[str, int]:
    init_db(db_path)
    conn = get_connection(db_path)
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    prev_iso = (now - timedelta(hours=24)).isoformat()

    try:
        # 1. Seeds
        demo_seeds = [
            ("keyword", "faceless youtube automation", "en", 1),
            ("channel", "UC_DEMO_EN_001", "en", 1),
            ("keyword", "tâm lý học hành vi", "vi", 1),
            ("channel", "UC_DEMO_VI_001", "vi", 1),
        ]
        for kind, value, lang, enabled in demo_seeds:
            conn.execute(
                """
                INSERT OR IGNORE INTO seeds (kind, value, language, enabled, created_at, last_status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (kind, value, lang, enabled, now_iso, "DEMO_SEEDED"),
            )

        # 2. Channels (2 channels: EN & VI, both relatively new)
        demo_channels = [
            ("UC_DEMO_EN_001", "Signal Breakdown Lab", (now - timedelta(days=120)).isoformat(), 18500, "en", "UU_DEMO_EN_001"),
            ("UC_DEMO_VI_001", "Tư Duy Hệ Thống VN", (now - timedelta(days=95)).isoformat(), 12000, "vi", "UU_DEMO_VI_001"),
        ]
        for ch_id, title, pub_at, subs, lang, upl in demo_channels:
            conn.execute(
                """
                INSERT OR REPLACE INTO channels
                (channel_id, title, published_at, subscriber_count, language, uploads_playlist_id, last_synced_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (ch_id, title, pub_at, subs, lang, upl, now_iso),
            )

        # 3. Videos (>= 4 per channel so median-multiple works per swipe.py)
        demo_videos = [
            # EN channel (median ~ 15,000; outlier video has 165,000 -> ~11x!)
            ("demo_en_v1", "UC_DEMO_EN_001", "97% of Faceless Channels Quit Before Video 30 — Here's Why",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=4)).isoformat(), 485, 165000, 9200, 640, 0, 128000),
            ("demo_en_v2", "UC_DEMO_EN_001", "Why Your 0-3s Hook Fails on Shorts",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=6)).isoformat(), 48, 84000, 5100, 310, 1, 69000),
            ("demo_en_v3", "UC_DEMO_EN_001", "Basic Audio Mixing Setup for Voiceovers",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=12)).isoformat(), 520, 15000, 610, 45, 0, 14600),
            ("demo_en_v4", "UC_DEMO_EN_001", "My Weekly Upload Checklist",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=18)).isoformat(), 410, 12000, 420, 32, 0, 11800),
            ("demo_en_v5", "UC_DEMO_EN_001", "Testing Free Fonts for Thumbnails",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=25)).isoformat(), 380, 14000, 500, 29, 0, 13850),
            # VI channel (median ~ 11,000; outlier Short has 96,000 -> ~8.7x!)
            ("demo_vi_v1", "UC_DEMO_VI_001", "Hiệu ứng tâm lý khiến người xem không thể lướt qua 3 giây đầu",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=3)).isoformat(), 52, 96000, 6400, 412, 1, 74000),
            ("demo_vi_v2", "UC_DEMO_VI_001", "3 lỗi kịch bản khiến video rớt 60% người xem ở phút đầu",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=7)).isoformat(), 540, 46000, 2900, 185, 0, 39500),
            ("demo_vi_v3", "UC_DEMO_VI_001", "Cách sắp xếp lịch làm nội dung mỗi tuần",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=14)).isoformat(), 600, 11000, 380, 24, 0, 10800),
            ("demo_vi_v4", "UC_DEMO_VI_001", "So sánh 2 cách đặt tiêu đề phổ biến",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=21)).isoformat(), 470, 9500, 310, 19, 0, 9400),
            ("demo_vi_v5", "UC_DEMO_VI_001", "Tổng kết bài học sau 10 video đầu tiên",
             "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", (now - timedelta(days=28)).isoformat(), 510, 10500, 340, 22, 0, 10400),
        ]

        for vid, ch_id, title, thumb, pub_at, dur, vc, lc, cc, is_short, prev_vc in demo_videos:
            conn.execute(
                """
                INSERT OR REPLACE INTO videos (
                    video_id, channel_id, title, thumbnail_url, published_at,
                    duration_sec, view_count, like_count, comment_count, is_short
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (vid, ch_id, title, thumb, pub_at, dur, vc, lc, cc, is_short),
            )
            conn.execute("DELETE FROM view_snapshots WHERE video_id = ?", (vid,))
            conn.execute(
                "INSERT INTO view_snapshots (video_id, captured_at, view_count) VALUES (?, ?, ?)",
                (vid, prev_iso, prev_vc),
            )
            conn.execute(
                "INSERT INTO view_snapshots (video_id, captured_at, view_count) VALUES (?, ?, ?)",
                (vid, now_iso, vc),
            )

        recalc = recalculate_all_outliers(conn)

        # 4. Seed 1 READY_FOR_AGENT sample job so Deep Dive panel has instant content
        existing_job = conn.execute("SELECT id FROM jobs WHERE video_id = 'demo_en_v1'").fetchone()
        if not existing_job:
            sample_comments = [
                {"author": "@indie_maker", "text": "The 0-3s breakdown saved my retention graph!", "likes": 142},
                {"author": "@vids_daily", "text": "Can you share the checklist for pacing cuts?", "likes": 68},
            ]
            sample_transcript = (
                "97% of faceless channels quit before video 30. It is not because the algorithm hates them. "
                "It is because their first 15 seconds repeat the thumbnail word-for-word instead of opening a curiosity gap."
            )
            brief = {
                "source_outlier_id": "demo_en_v1",
                "url": "https://www.youtube.com/watch?v=demo_en_v1",
                "title": "97% of Faceless Channels Quit Before Video 30 — Here's Why",
                "channel_name": "Signal Breakdown Lab",
                "outlier_score": 11.0,
                "language": "en",
                "target_channel_id": "ch_template_001",
                "transcript_text": sample_transcript,
                "top_comments": sample_comments,
                "notes": "Demo job pre-populated for Deep Dive inspection.",
            }
            conn.execute(
                """
                INSERT INTO jobs (
                    video_id, url, title, channel_name, language, outlier_score,
                    target_channel_id, status, notes, transcript_text,
                    comments_json, topic_brief_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "demo_en_v1",
                    brief["url"],
                    brief["title"],
                    brief["channel_name"],
                    "en",
                    11.0,
                    "ch_template_001",
                    "READY_FOR_AGENT",
                    brief["notes"],
                    sample_transcript,
                    json.dumps(sample_comments, ensure_ascii=False),
                    json.dumps(brief, ensure_ascii=False, indent=2),
                    now_iso,
                    now_iso,
                ),
            )

        conn.execute(
            """
            INSERT INTO harvester_runs (started_at, finished_at, status, channels_synced, videos_upserted, message)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (utc_now_iso(), utc_now_iso(), "DEMO_SEEDED", len(demo_channels), len(demo_videos), "Seeded demo dataset."),
        )
        conn.commit()
        return {"channels": len(demo_channels), "videos": len(demo_videos), "scored": recalc["videos_scored"]}
    finally:
        conn.close()


if __name__ == "__main__":
    summary = seed_demo()
    print(f"[seed_demo_data] Done: {summary}")
