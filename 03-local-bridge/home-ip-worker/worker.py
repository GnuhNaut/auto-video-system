#!/usr/bin/env python3
"""Home-IP Worker for 03-local-bridge.

Polls the Research API (`VPS_API_URL`, default http://127.0.0.1:8000) for NEED_SCRAPE jobs,
runs `yt-dlp` using the home residential IP to fetch ONLY subtitles/transcript and up to
150 top comments (NEVER downloads video media), stores temp artifacts in `_runtime/tmp/`
and deletes them immediately after reading, then posts results back to the API.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MAX_COMMENTS = 150


def read_dotenv(root: Path = PROJECT_ROOT) -> dict[str, str]:
    env_file = root / ".env"
    values: dict[str, str] = {}
    if not env_file.is_file():
        return values
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def get_config(root: Path = PROJECT_ROOT) -> dict[str, Any]:
    dotenv = read_dotenv(root)
    api_url = (
        os.environ.get("VPS_API_URL")
        or dotenv.get("VPS_API_URL")
        or "http://127.0.0.1:8000"
    ).rstrip("/")
    api_secret = (
        os.environ.get("VPS_API_SECRET")
        or dotenv.get("VPS_API_SECRET")
        or "change_me_secret"
    )
    tmp_raw = os.environ.get("RUNTIME_TMP_DIR") or dotenv.get("RUNTIME_TMP_DIR") or "./_runtime/tmp"
    tmp_path = Path(tmp_raw)
    if not tmp_path.is_absolute():
        tmp_path = (root / tmp_path).resolve()
    return {
        "api_url": api_url,
        "api_secret": api_secret,
        "tmp_dir": tmp_path,
    }


def parse_subtitle_to_clean_text(sub_path: Path) -> str:
    """Convert a .vtt or .srt subtitle file into deduplicated clean plain text."""
    raw = sub_path.read_text(encoding="utf-8", errors="replace")
    lines: list[str] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("WEBVTT") or s.startswith("Kind:") or s.startswith("Language:"):
            continue
        if "-->" in s:
            continue
        if s.isdigit():
            continue
        # Strip VTT inline tags like <c>, <00:00:01.000>, etc. and unescape HTML entities
        cleaned = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").strip()
        if not cleaned:
            continue
        if lines and lines[-1] == cleaned:
            continue
        lines.append(cleaned)
    return " ".join(lines)


def scrape_video_with_ytdlp(
    url: str,
    tmp_base: Path,
    language: str = "en",
    max_comments: int = MAX_COMMENTS,
    ytdlp_bin: str = "yt-dlp",
) -> dict[str, Any]:
    """Run yt-dlp to extract ONLY metadata, subtitles/transcript, and <= 150 comments."""
    job_tmp = tmp_base / f"scrape_{uuid.uuid4().hex[:10]}"
    job_tmp.mkdir(parents=True, exist_ok=True)
    try:
        out_tmpl = str(job_tmp / "%(id)s.%(ext)s")
        # Deduplicate subtitle language list while preserving priority order
        dedup_langs: list[str] = []
        for code in (language, "en", "vi"):
            c = (code or "").strip().lower()
            if c and c not in dedup_langs:
                dedup_langs.append(c)
        sub_langs = ",".join(dedup_langs)
        cmd = [
            ytdlp_bin,
            "--skip-download",
            "--no-playlist",
            "--write-info-json",
            "--write-comments",
            "--extractor-args",
            f"youtube:max_comments={max_comments},{max_comments},0,0",
            "--write-sub",
            "--write-auto-sub",
            "--sub-langs",
            sub_langs,
            "--sub-format",
            "vtt/srt/best",
            "--sleep-subtitles",
            "1",
            "-o",
            out_tmpl,
            url,
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "yt-dlp failed").strip()
            raise RuntimeError(f"yt-dlp exited {proc.returncode}: {err[:400]}")

        # 1. Read info.json for metadata & comments
        info_files = list(job_tmp.glob("*.info.json"))
        title = ""
        channel_name = ""
        detected_lang = language
        comments: list[dict[str, Any]] = []

        if info_files:
            info = json.loads(info_files[0].read_text(encoding="utf-8", errors="replace"))
            title = str(info.get("title") or "")
            channel_name = str(info.get("channel") or info.get("uploader") or "")
            if info.get("language"):
                detected_lang = str(info["language"]).split("-")[0].lower()
            raw_comments = info.get("comments") or []
            # Sort by like_count desc and cap at max_comments
            raw_comments.sort(key=lambda c: int(c.get("like_count") or 0), reverse=True)
            for c in raw_comments[:max_comments]:
                text = str(c.get("text") or "").strip()
                if not text:
                    continue
                comments.append(
                    {
                        "author": str(c.get("author") or "anonymous"),
                        "text": text,
                        "likes": int(c.get("like_count") or 0),
                    }
                )

        # 2. Read subtitle file (prefer requested language, fallback to any .vtt/.srt)
        sub_files = list(job_tmp.glob("*.vtt")) + list(job_tmp.glob("*.srt"))
        transcript_text = ""
        if sub_files:
            preferred = [p for p in sub_files if f".{language}" in p.name.lower()]
            chosen = preferred[0] if preferred else sub_files[0]
            transcript_text = parse_subtitle_to_clean_text(chosen)

        return {
            "title": title,
            "channel_name": channel_name,
            "language": detected_lang,
            "transcript_text": transcript_text,
            "comments": comments,
        }
    finally:
        # Clean temp directory immediately after reading
        shutil.rmtree(job_tmp, ignore_errors=True)


def process_one_job(
    client: httpx.Client,
    api_url: str,
    api_secret: str,
    tmp_dir: Path,
    *,
    jitter_range: tuple[float, float] = (2.0, 5.0),
    scrape_fn=scrape_video_with_ytdlp,
) -> dict[str, Any]:
    """Poll one NEED_SCRAPE job, scrape via home IP, and submit result back to API."""
    headers = {"X-API-Key": api_secret}
    resp = client.get(f"{api_url}/api/worker/next-scrape", headers=headers)
    resp.raise_for_status()
    job = resp.json().get("job")
    if not job:
        return {"processed": False, "reason": "queue_empty"}

    job_id = int(job["id"])
    url = str(job["url"])
    language = str(job.get("language") or "en")

    # Random jitter 2-5s to stay polite to YouTube
    lo, hi = jitter_range
    if hi > 0:
        time.sleep(random.uniform(lo, hi))

    try:
        scraped = scrape_fn(url, tmp_dir, language=language, max_comments=MAX_COMMENTS)
        payload = {
            "success": True,
            "title": scraped.get("title") or job.get("title") or "",
            "channel_name": scraped.get("channel_name") or job.get("channel_name") or "",
            "language": scraped.get("language") or language,
            "transcript_text": scraped.get("transcript_text") or "",
            "comments": scraped.get("comments") or [],
            "error_message": "",
        }
    except Exception as exc:
        payload = {
            "success": False,
            "transcript_text": "",
            "comments": [],
            "error_message": str(exc),
        }

    post_resp = client.post(
        f"{api_url}/api/worker/jobs/{job_id}/scrape-result",
        headers=headers,
        json=payload,
    )
    post_resp.raise_for_status()
    return {"processed": True, "job_id": job_id, "success": payload["success"], "result": post_resp.json()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Home-IP yt-dlp worker for auto-video-system.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true", help="Process at most 1 job and exit.")
    mode.add_argument("--loop", action="store_true", help="Poll continuously in a loop.")
    parser.add_argument("--interval", type=int, default=30, help="Polling interval in seconds for --loop mode.")
    parser.add_argument("--no-jitter", action="store_true", help="Disable 2-5s random jitter (for testing).")
    args = parser.parse_args(argv)

    cfg = get_config()
    jitter = (0.0, 0.0) if args.no_jitter else (2.0, 5.0)

    with httpx.Client(timeout=30.0) as client:
        if args.once:
            res = process_one_job(
                client,
                cfg["api_url"],
                cfg["api_secret"],
                cfg["tmp_dir"],
                jitter_range=jitter,
            )
            print(f"[home-ip-worker] {res}")
            return 0

        print(f"[home-ip-worker] Polling {cfg['api_url']} every {args.interval}s (Ctrl+C to stop)...")
        try:
            while True:
                try:
                    res = process_one_job(
                        client,
                        cfg["api_url"],
                        cfg["api_secret"],
                        cfg["tmp_dir"],
                        jitter_range=jitter,
                    )
                    if res["processed"]:
                        print(f"[home-ip-worker] Processed job #{res['job_id']} (success={res['success']})")
                except Exception as exc:
                    print(f"[home-ip-worker] Error: {exc}", file=sys.stderr)
                time.sleep(max(1, args.interval))
        except KeyboardInterrupt:
            print("\n[home-ip-worker] Stopped.")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
