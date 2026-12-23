"""Unit & integration tests for 02-research-vps (DB WAL, Outlier Engine, Harvester, FastAPI)."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

RESEARCH_ROOT = Path(__file__).resolve().parent.parent
for sub in ("database", "outlier-engine", "api-harvester", "backend-api"):
    p = str(RESEARCH_ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from db import get_connection, init_db  # noqa: E402
from engine import (  # noqa: E402
    classify_title_formula,
    compute_channel_median_multiples,
    compute_view_to_sub_ratio,
    compute_views_per_24h,
)
from harvester import QuotaExhaustedError, YouTubeKeyRotator, parse_iso8601_duration  # noqa: E402
from main import create_app  # noqa: E402
from seed_demo_data import seed_demo  # noqa: E402

AUTH_HEADERS = {"X-API-Key": "test_secret_123"}


def test_sqlite_wal_mode_enabled(tmp_path: Path) -> None:
    db_file = tmp_path / "research.db"
    init_db(db_file)
    conn = get_connection(db_file)
    try:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(mode).lower() == "wal"
    finally:
        conn.close()


def test_outlier_engine_inherits_swipe_median_rule() -> None:
    # Channel A has 4 videos (median of [100, 100, 100, 500] = 100 -> outlier = 5.0x)
    # Channel B has only 2 videos (< 4 -> skipped as thin channel, score 0.0)
    videos = [
        {"video_id": "a1", "channel_id": "chA", "view_count": 100},
        {"video_id": "a2", "channel_id": "chA", "view_count": 100},
        {"video_id": "a3", "channel_id": "chA", "view_count": 100},
        {"video_id": "a4", "channel_id": "chA", "view_count": 500},
        {"video_id": "b1", "channel_id": "chB", "view_count": 9000},
        {"video_id": "b2", "channel_id": "chB", "view_count": 1000},
    ]
    scores, thin = compute_channel_median_multiples(videos)
    assert scores["a4"] == 5.0
    assert scores["a1"] == 1.0
    assert scores["b1"] == 0.0
    assert ("chB", 2) in thin
    assert compute_view_to_sub_ratio(50000, 10000) == 5.0
    assert classify_title_formula("97% of channels quit before video 30") == "The Statistic"


def test_views_per_24h_from_snapshots() -> None:
    t_old = datetime(2026, 11, 20, 0, 0, 0, tzinfo=timezone.utc)
    t_24h = datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone.utc)
    t_now = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)
    # Should compare t_now against t_24h (closest to 24h ago), not t_old (30 days ago)
    rate = compute_views_per_24h([
        (t_old.isoformat(), 100),
        (t_24h.isoformat(), 1000),
        (t_now.isoformat(), 3500),
    ])
    assert rate == 2500.0


def test_youtube_key_rotator_switches_on_403_quota() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        used_key = request.url.params.get("key", "")
        calls.append(used_key)
        if used_key == "k1":
            return httpx.Response(
                403,
                json={"error": {"errors": [{"reason": "quotaExceeded"}], "message": "Quota exceeded"}},
            )
        return httpx.Response(200, json={"items": [{"id": "ok"}]})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        rotator = YouTubeKeyRotator(["k1", "k2"], client=client)
        data = rotator.get_json("videos", {"part": "snippet", "id": "abc"})
        assert data["items"][0]["id"] == "ok"
        assert calls == ["k1", "k2"]

    assert parse_iso8601_duration("PT1M5S") == 65
    assert parse_iso8601_duration("PT45S") == 45


def test_youtube_key_rotator_raises_when_all_exhausted() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"errors": [{"reason": "quotaExceeded"}]}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        rotator = YouTubeKeyRotator(["k1", "k2"], client=client)
        with pytest.raises(QuotaExhaustedError):
            rotator.get_json("videos", {"part": "snippet"})


def test_backend_api_full_lifecycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VPS_API_SECRET", "test_secret_123")
    db_file = tmp_path / "api_test.db"
    seed_demo(db_file)

    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        # Unauthorized request blocked
        assert client.get("/api/outliers").status_code == 401

        # Filter outliers
        res = client.get("/api/outliers", params={"language": "en", "min_outlier_score": 2.0}, headers=AUTH_HEADERS)
        assert res.status_code == 200
        body = res.json()
        assert body["count"] >= 1
        assert all(item["language"] == "en" for item in body["items"])

        # Seed CRUD
        s_create = client.post(
            "/api/seeds",
            json={"kind": "keyword", "value": "ai storytelling", "language": "en"},
            headers=AUTH_HEADERS,
        )
        assert s_create.status_code == 200
        seed_id = s_create.json()["id"]
        assert client.delete(f"/api/seeds/{seed_id}", headers=AUTH_HEADERS).status_code == 200

        # Create manual URL job -> worker claims -> worker submits scrape result -> topic-brief valid
        j_create = client.post(
            "/api/jobs/from-video",
            json={"url": "https://www.youtube.com/watch?v=abc123XYZ99", "language": "en", "target_channel_id": "ch_en_01"},
            headers=AUTH_HEADERS,
        )
        assert j_create.status_code == 200
        job_id = j_create.json()["id"]
        assert j_create.json()["status"] == "NEED_SCRAPE"

        # Worker polls next-scrape
        next_res = client.get("/api/worker/next-scrape", headers=AUTH_HEADERS)
        assert next_res.status_code == 200
        assert next_res.json()["job"]["id"] == job_id
        assert next_res.json()["job"]["status"] == "SCRAPING"

        # Worker submits result
        sub_res = client.post(
            f"/api/worker/jobs/{job_id}/scrape-result",
            json={
                "success": True,
                "title": "Why 90% of Shorts Die at 2 Seconds",
                "channel_name": "Retention Lab",
                "language": "en",
                "transcript_text": "Most shorts fail in the first two seconds.",
                "comments": [{"author": "@u1", "text": "Super clear!", "likes": 12}],
            },
            headers=AUTH_HEADERS,
        )
        assert sub_res.status_code == 200
        assert sub_res.json()["status"] == "READY_FOR_AGENT"

        # Patch job status & notes
        patch_res = client.patch(
            f"/api/jobs/{job_id}",
            json={"status": "APPROVED", "notes": "Ready for 02-strategist"},
            headers=AUTH_HEADERS,
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["status"] == "APPROVED"

        # Fetch validated topic_brief.json
        brief_res = client.get(f"/api/jobs/{job_id}/topic-brief", headers=AUTH_HEADERS)
        assert brief_res.status_code == 200
        brief = brief_res.json()
        assert brief["source_outlier_id"] == "abc123XYZ99"
        assert brief["target_channel_id"] == "ch_en_01"
        assert brief["notes"] == "Ready for 02-strategist"

        # Duplicate active job prevention
        dup_res = client.post(
            "/api/jobs/from-video",
            json={"url": "https://www.youtube.com/watch?v=abc123XYZ99", "language": "en"},
            headers=AUTH_HEADERS,
        )
        assert dup_res.status_code == 200
        assert dup_res.json()["duplicate"] is True
        assert dup_res.json()["id"] == job_id

        # Stale SCRAPING recovery (> 10 minutes)
        j2 = client.post(
            "/api/jobs/from-video",
            json={"url": "https://www.youtube.com/watch?v=staleVid999", "language": "en"},
            headers=AUTH_HEADERS,
        ).json()
        stale_ts = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
        conn = get_connection(db_file)
        try:
            conn.execute(
                "UPDATE jobs SET status = 'SCRAPING', updated_at = ? WHERE id = ?",
                (stale_ts, j2["id"]),
            )
            conn.commit()
        finally:
            conn.close()
        rec_res = client.get("/api/worker/next-scrape", headers=AUTH_HEADERS)
        assert rec_res.status_code == 200
        assert rec_res.json()["job"]["id"] == j2["id"]
        assert rec_res.json()["job"]["status"] == "SCRAPING"
