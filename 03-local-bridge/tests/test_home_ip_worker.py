"""Unit tests for 03-local-bridge/home-ip-worker/worker.py (mocked yt-dlp & API, uses tmp_path)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
WORKER_DIR = PROJECT_ROOT / "03-local-bridge" / "home-ip-worker"
if str(WORKER_DIR) not in sys.path:
    sys.path.insert(0, str(WORKER_DIR))

import worker  # noqa: E402


def test_parse_subtitle_to_clean_text_deduplicates_vtt(tmp_path: Path) -> None:
    vtt = tmp_path / "sample.en.vtt"
    vtt.write_text(
        "WEBVTT\nKind: captions\nLanguage: en\n\n"
        "00:00:00.000 --> 00:00:02.000\n<c>Hello</c> &amp; world&#39;s&nbsp;best\n\n"
        "00:00:02.000 --> 00:00:04.000\nHello &amp; world&#39;s&nbsp;best\n\n"
        "00:00:04.000 --> 00:00:06.000\nSecond line here\n",
        encoding="utf-8",
    )
    text = worker.parse_subtitle_to_clean_text(vtt)
    assert text == "Hello & world's best Second line here"


def test_scrape_video_with_ytdlp_cleans_tmp_and_caps_comments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tmp_base = tmp_path / "tmp"
    tmp_base.mkdir()

    def fake_run(cmd: list[str], **_kwargs) -> MagicMock:
        # Verify --skip-download, top-level comments only, deduplicated sub-langs, and sleep-subtitles
        assert "--skip-download" in cmd
        assert "--write-comments" in cmd
        assert "youtube:max_comments=150,150,0,0" in cmd
        assert "--sleep-subtitles" in cmd
        assert cmd[cmd.index("--sub-langs") + 1] == "en,vi"
        out_idx = cmd.index("-o") + 1
        job_dir = Path(cmd[out_idx]).parent

        info_data = {
            "id": "vid123",
            "title": "Test Video Title",
            "channel": "Demo Channel",
            "language": "en-US",
            "comments": [
                {"author": f"@u{i}", "text": f"Comment {i}", "like_count": i}
                for i in range(200)
            ],
        }
        (job_dir / "vid123.info.json").write_text(json.dumps(info_data), encoding="utf-8")
        (job_dir / "vid123.en.vtt").write_text(
            "WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nClean transcript line.\n",
            encoding="utf-8",
        )
        m = MagicMock()
        m.returncode = 0
        m.stdout = ""
        m.stderr = ""
        return m

    monkeypatch.setattr(worker.subprocess, "run", fake_run)
    res = worker.scrape_video_with_ytdlp(
        "https://www.youtube.com/watch?v=vid123",
        tmp_base,
        language="en",
        max_comments=150,
    )
    assert res["title"] == "Test Video Title"
    assert res["channel_name"] == "Demo Channel"
    assert res["language"] == "en"
    assert res["transcript_text"] == "Clean transcript line."
    assert len(res["comments"]) == 150
    assert res["comments"][0]["likes"] == 199
    # Verify temp subfolder was deleted immediately after reading
    assert list(tmp_base.iterdir()) == []


def test_process_one_job_success_and_empty_queue(tmp_path: Path) -> None:
    posted: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("X-API-Key") == "sec"
        if request.url.path == "/api/worker/next-scrape":
            if not posted:
                return httpx.Response(
                    200,
                    json={
                        "job": {
                            "id": 7,
                            "video_id": "abc",
                            "url": "https://www.youtube.com/watch?v=abc",
                            "language": "en",
                        }
                    },
                )
            return httpx.Response(200, json={"job": None})
        if request.url.path == "/api/worker/jobs/7/scrape-result":
            body = json.loads(request.content.decode("utf-8"))
            posted.append(body)
            return httpx.Response(200, json={"id": 7, "status": "READY_FOR_AGENT"})
        return httpx.Response(404)

    def fake_scrape(_url: str, _tmp: Path, **_kw) -> dict:
        return {
            "title": "Scraped Title",
            "channel_name": "Scraped Channel",
            "language": "en",
            "transcript_text": "Transcript body",
            "comments": [{"author": "@a", "text": "Nice", "likes": 5}],
        }

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        r1 = worker.process_one_job(
            client,
            "http://127.0.0.1:8000",
            "sec",
            tmp_path,
            jitter_range=(0.0, 0.0),
            scrape_fn=fake_scrape,
        )
        assert r1["processed"] is True
        assert r1["success"] is True
        assert posted[0]["title"] == "Scraped Title"

        r2 = worker.process_one_job(
            client,
            "http://127.0.0.1:8000",
            "sec",
            tmp_path,
            jitter_range=(0.0, 0.0),
            scrape_fn=fake_scrape,
        )
        assert r2["processed"] is False
        assert r2["reason"] == "queue_empty"
