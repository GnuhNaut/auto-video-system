"""YouTube Data API v3 Harvester with multi-key quota rotation.

Prioritizes low-quota endpoints: channels.list (1 unit), playlistItems.list (1 unit),
videos.list (1 unit). Minimizes search.list (100 units) usage.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

RESEARCH_ROOT = Path(__file__).resolve().parent.parent
for sub in ("database", "outlier-engine"):
    p = str(RESEARCH_ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from db import get_connection, init_db, read_dotenv_value, utc_now_iso  # noqa: E402
from engine import recalculate_all_outliers  # noqa: E402

logger = logging.getLogger("auto_video.harvester")

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
ISO_DURATION_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


class QuotaExhaustedError(RuntimeError):
    """Raised when all configured YouTube API keys have exhausted their quota."""


def parse_iso8601_duration(duration: str | None) -> int:
    if not duration:
        return 0
    m = ISO_DURATION_RE.match(duration.strip())
    if not m:
        return 0
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def load_api_keys(explicit_keys: list[str] | None = None) -> list[str]:
    if explicit_keys is not None:
        return [k.strip() for k in explicit_keys if k.strip()]
    raw = os.environ.get("YOUTUBE_API_KEYS") or read_dotenv_value("YOUTUBE_API_KEYS") or ""
    return [k.strip() for k in raw.split(",") if k.strip() and k.strip() not in {"key1", "key2", "key3"}]


class YouTubeKeyRotator:
    """Cycles through multiple free YouTube Data API v3 keys upon 403 quotaExceeded."""

    def __init__(self, keys: list[str], client: httpx.Client | None = None) -> None:
        self.keys = [k.strip() for k in keys if k.strip()]
        self.index = 0
        self._client = client

    @property
    def current_key(self) -> str:
        if not self.keys:
            raise QuotaExhaustedError("No YouTube API keys configured in YOUTUBE_API_KEYS.")
        return self.keys[self.index]

    def _is_quota_error(self, response: httpx.Response) -> bool:
        if response.status_code != 403:
            return False
        try:
            payload = response.json()
            errors = payload.get("error", {}).get("errors", [])
            for err in errors:
                reason = str(err.get("reason", ""))
                if reason in {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"}:
                    return True
            msg = str(payload.get("error", {}).get("message", "")).lower()
            return "quota" in msg
        except Exception:
            return "quota" in response.text.lower()

    def get_json(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        if not self.keys:
            raise QuotaExhaustedError("No YouTube API keys configured in YOUTUBE_API_KEYS.")

        own_client = self._client is None
        client = self._client or httpx.Client(timeout=20.0)
        attempts = 0
        try:
            while attempts < len(self.keys):
                key = self.keys[self.index]
                req_params = {**params, "key": key}
                resp = client.get(f"{YOUTUBE_API_BASE}/{endpoint}", params=req_params)
                if resp.status_code == 200:
                    return resp.json()
                if self._is_quota_error(resp):
                    logger.warning(
                        "YouTube API key #%d hit 403 quotaExceeded; rotating to next key.",
                        self.index + 1,
                    )
                    self.index = (self.index + 1) % len(self.keys)
                    attempts += 1
                    continue
                resp.raise_for_status()
            raise QuotaExhaustedError("All configured YouTube API keys hit quotaExceeded.")
        finally:
            if own_client:
                client.close()


def sync_channel_videos(
    conn: sqlite3.Connection,
    rotator: YouTubeKeyRotator,
    channel_id: str,
    language: str = "en",
    max_videos: int = 15,
) -> int:
    """Sync channel metadata + latest uploads via channels.list -> playlistItems.list -> videos.list."""
    now = utc_now_iso()
    ch_data = rotator.get_json(
        "channels",
        {"part": "snippet,statistics,contentDetails", "id": channel_id},
    )
    items = ch_data.get("items", [])
    if not items:
        return 0

    ch = items[0]
    snippet = ch.get("snippet", {})
    stats = ch.get("statistics", {})
    uploads_id = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads", "")

    conn.execute(
        """
        INSERT INTO channels (channel_id, title, published_at, subscriber_count, language, uploads_playlist_id, last_synced_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(channel_id) DO UPDATE SET
            title=excluded.title,
            published_at=excluded.published_at,
            subscriber_count=excluded.subscriber_count,
            language=excluded.language,
            uploads_playlist_id=excluded.uploads_playlist_id,
            last_synced_at=excluded.last_synced_at
        """,
        (
            channel_id,
            snippet.get("title", channel_id),
            snippet.get("publishedAt"),
            int(stats.get("subscriberCount", 0) or 0),
            language,
            uploads_id,
            now,
        ),
    )

    if not uploads_id:
        conn.commit()
        return 0

    pl_data = rotator.get_json(
        "playlistItems",
        {"part": "contentDetails", "playlistId": uploads_id, "maxResults": min(50, max_videos)},
    )
    video_ids = [
        it.get("contentDetails", {}).get("videoId")
        for it in pl_data.get("items", [])
        if it.get("contentDetails", {}).get("videoId")
    ]
    if not video_ids:
        conn.commit()
        return 0

    vids_data = rotator.get_json(
        "videos",
        {"part": "snippet,statistics,contentDetails", "id": ",".join(video_ids[:50])},
    )
    upserted = 0
    for item in vids_data.get("items", []):
        vid = item.get("id")
        if not vid:
            continue
        v_snip = item.get("snippet", {})
        v_stats = item.get("statistics", {})
        v_cd = item.get("contentDetails", {})
        thumbs = v_snip.get("thumbnails", {})
        thumb_url = (
            thumbs.get("high", {}).get("url")
            or thumbs.get("medium", {}).get("url")
            or thumbs.get("default", {}).get("url")
            or ""
        )
        duration_sec = parse_iso8601_duration(v_cd.get("duration"))
        is_short = 1 if 0 < duration_sec <= 60 else 0
        view_count = int(v_stats.get("viewCount", 0) or 0)
        like_count = int(v_stats.get("likeCount", 0) or 0)
        comment_count = int(v_stats.get("commentCount", 0) or 0)

        conn.execute(
            """
            INSERT INTO videos (
                video_id, channel_id, title, thumbnail_url, published_at,
                duration_sec, view_count, like_count, comment_count, is_short
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(video_id) DO UPDATE SET
                title=excluded.title,
                thumbnail_url=excluded.thumbnail_url,
                published_at=excluded.published_at,
                duration_sec=excluded.duration_sec,
                view_count=excluded.view_count,
                like_count=excluded.like_count,
                comment_count=excluded.comment_count,
                is_short=excluded.is_short
            """,
            (
                vid,
                channel_id,
                v_snip.get("title", ""),
                thumb_url,
                v_snip.get("publishedAt"),
                duration_sec,
                view_count,
                like_count,
                comment_count,
                is_short,
            ),
        )
        conn.execute(
            "INSERT INTO view_snapshots (video_id, captured_at, view_count) VALUES (?, ?, ?)",
            (vid, now, view_count),
        )
        upserted += 1

    conn.commit()
    return upserted


def run_harvest_cycle(
    db_path: str | Path | None = None,
    api_keys: list[str] | None = None,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Run one harvest pass over all enabled seeds."""
    init_db(db_path)
    conn = get_connection(db_path)
    started_at = utc_now_iso()
    keys = load_api_keys(api_keys)

    cur = conn.execute(
        "INSERT INTO harvester_runs (started_at, status, message) VALUES (?, ?, ?)",
        (started_at, "RUNNING", "Started harvest cycle"),
    )
    run_id = cur.lastrowid
    conn.commit()

    channels_synced = 0
    videos_upserted = 0
    try:
        seeds = conn.execute("SELECT * FROM seeds WHERE enabled = 1").fetchall()
        if not keys:
            msg = "No real YOUTUBE_API_KEYS configured; skipped remote API calls (use seed_demo_data.py or manual URL)."
            conn.execute(
                "UPDATE harvester_runs SET finished_at=?, status=?, message=? WHERE id=?",
                (utc_now_iso(), "SKIPPED_NO_KEYS", msg, run_id),
            )
            conn.commit()
            return {
                "run_id": run_id,
                "status": "SKIPPED_NO_KEYS",
                "channels_synced": 0,
                "videos_upserted": 0,
                "message": msg,
            }

        rotator = YouTubeKeyRotator(keys, client=client)
        for seed in seeds:
            kind = seed["kind"]
            val = seed["value"]
            lang = seed["language"]
            now = utc_now_iso()
            if kind == "channel":
                count = sync_channel_videos(conn, rotator, val, language=lang)
                channels_synced += 1
                videos_upserted += count
                conn.execute(
                    "UPDATE seeds SET last_run_at=?, last_status=? WHERE id=?",
                    (now, f"OK ({count} videos)", seed["id"]),
                )
            elif kind == "keyword":
                # Search recent videos (last 60 days) to discover niche branded channels
                published_after = (datetime.now(timezone.utc) - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
                search_res = rotator.get_json(
                    "search",
                    {
                        "part": "snippet",
                        "q": val,
                        "type": "video",
                        "publishedAfter": published_after,
                        "relevanceLanguage": lang,
                        "maxResults": 10,
                    },
                )
                seen_chs: set[str] = set()
                found_chs: list[str] = []
                for it in search_res.get("items", []):
                    cid = it.get("snippet", {}).get("channelId")
                    if cid and cid not in seen_chs:
                        seen_chs.add(cid)
                        found_chs.append(cid)
                kw_vids = 0
                for ch_id in found_chs:
                    kw_vids += sync_channel_videos(conn, rotator, ch_id, language=lang, max_videos=10)
                    channels_synced += 1
                videos_upserted += kw_vids
                conn.execute(
                    "UPDATE seeds SET last_run_at=?, last_status=? WHERE id=?",
                    (now, f"OK ({len(found_chs)} ch, {kw_vids} vids)", seed["id"]),
                )
            conn.commit()

        recalc = recalculate_all_outliers(conn)
        msg = f"Synced {channels_synced} channel(s), {videos_upserted} video(s), scored {recalc['videos_scored']}."
        conn.execute(
            """
            UPDATE harvester_runs
            SET finished_at=?, status=?, channels_synced=?, videos_upserted=?, message=?
            WHERE id=?
            """,
            (utc_now_iso(), "SUCCESS", channels_synced, videos_upserted, msg, run_id),
        )
        conn.commit()
        return {
            "run_id": run_id,
            "status": "SUCCESS",
            "channels_synced": channels_synced,
            "videos_upserted": videos_upserted,
            "message": msg,
        }
    except Exception as exc:
        err_msg = str(exc)
        conn.execute(
            "UPDATE harvester_runs SET finished_at=?, status=?, message=? WHERE id=?",
            (utc_now_iso(), "FAILED", err_msg, run_id),
        )
        conn.commit()
        return {
            "run_id": run_id,
            "status": "FAILED",
            "channels_synced": channels_synced,
            "videos_upserted": videos_upserted,
            "message": err_msg,
        }
    finally:
        conn.close()


if __name__ == "__main__":
    result = run_harvest_cycle()
    print(result)
