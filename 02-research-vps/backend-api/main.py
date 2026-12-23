"""FastAPI Backend for 02-research-vps (Local-first, Docker/VPS ready)."""

from __future__ import annotations

import json
import os
import re
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

RESEARCH_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = RESEARCH_ROOT.parent
SCHEMAS_ROOT = PROJECT_ROOT / "01-skills-and-governance" / "schemas"

for p in (
    str(RESEARCH_ROOT / "database"),
    str(RESEARCH_ROOT / "outlier-engine"),
    str(RESEARCH_ROOT / "api-harvester"),
    str(SCHEMAS_ROOT),
):
    if p not in sys.path:
        sys.path.insert(0, p)

from db import get_connection, init_db, read_dotenv_value, utc_now_iso  # noqa: E402
from engine import classify_title_formula, compute_view_to_sub_ratio  # noqa: E402
from harvester import run_harvest_cycle  # noqa: E402
from models import TopicBrief  # noqa: E402

YT_ID_PATTERNS = (
    re.compile(r"(?:v=|/shorts/|youtu\.be/|/embed/)([A-Za-z0-9_-]{6,20})"),
)


def extract_youtube_video_id(url: str) -> str:
    for pat in YT_ID_PATTERNS:
        m = pat.search(url)
        if m:
            return m.group(1)
    # Fallback deterministic slug
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", url)[-12:]
    return cleaned or "manual_video"


def get_api_secret() -> str:
    return (
        os.environ.get("VPS_API_SECRET")
        or read_dotenv_value("VPS_API_SECRET")
        or "change_me_secret"
    )


def verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    expected = get_api_secret()
    if not x_api_key or x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header")
    return x_api_key


def _build_topic_brief_payload(job_row: dict[str, Any]) -> TopicBrief:
    comments_raw = job_row.get("comments_json") or "[]"
    try:
        comments = json.loads(comments_raw) if isinstance(comments_raw, str) else comments_raw
    except json.JSONDecodeError:
        comments = []
    if not isinstance(comments, list):
        comments = []

    url_val = job_row.get("url") or f"https://www.youtube.com/watch?v={job_row['video_id']}"
    return TopicBrief(
        source_outlier_id=str(job_row["video_id"]),
        url=url_val,
        title=str(job_row.get("title") or f"YouTube Video {job_row['video_id']}"),
        channel_name=str(job_row.get("channel_name") or "Unknown Channel"),
        outlier_score=float(job_row.get("outlier_score") or 0.0),
        language=str(job_row.get("language") or "en"),
        target_channel_id=job_row.get("target_channel_id") or None,
        transcript_text=str(job_row.get("transcript_text") or ""),
        top_comments=comments,
        notes=str(job_row.get("notes") or ""),
    )


class CreateJobFromVideoRequest(BaseModel):
    video_id: str | None = None
    url: str | None = None
    language: str = "en"
    target_channel_id: str | None = None
    notes: str = ""


class PatchJobRequest(BaseModel):
    target_channel_id: str | None = None
    notes: str | None = None
    status: Literal[
        "NEW",
        "NEED_SCRAPE",
        "SCRAPING",
        "READY_FOR_AGENT",
        "APPROVED",
        "RENDERING",
        "DONE",
        "FAILED",
    ] | None = None


class CreateSeedRequest(BaseModel):
    kind: Literal["keyword", "channel"]
    value: str = Field(..., min_length=1)
    language: str = Field(default="en", min_length=2, max_length=16)
    enabled: bool = True


class ScrapeResultRequest(BaseModel):
    success: bool = True
    title: str | None = None
    channel_name: str | None = None
    language: str | None = None
    transcript_text: str = ""
    comments: list[dict[str, Any] | str] = Field(default_factory=list)
    error_message: str = ""


def create_app(db_path: str | Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db(db_path)
        yield

    app = FastAPI(
        title="auto-video-system Research API",
        version="2.0.0",
        lifespan=lifespan,
    )

    cors_raw = os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    origins = [o.strip() for o in cors_raw.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _conn():
        return get_connection(db_path)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # ---------------- Dashboard Endpoints ----------------

    @app.get("/api/outliers", dependencies=[Depends(verify_api_key)])
    def list_outliers(
        language: str | None = Query(default=None),
        max_channel_age_days: int | None = Query(default=None, ge=1),
        min_outlier_score: float = Query(default=0.0, ge=0.0),
        min_views_per_24h: float = Query(default=0.0, ge=0.0),
        is_short: bool | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        conn = _conn()
        try:
            sql = """
                SELECT
                    v.video_id, v.channel_id, v.title, v.thumbnail_url, v.published_at,
                    v.duration_sec, v.view_count, v.like_count, v.comment_count,
                    v.outlier_score, v.views_per_24h, v.is_short,
                    c.title AS channel_name, c.subscriber_count, c.language,
                    c.published_at AS channel_published_at
                FROM videos v
                JOIN channels c ON c.channel_id = v.channel_id
                WHERE v.outlier_score >= ? AND v.views_per_24h >= ?
            """
            params: list[Any] = [min_outlier_score, min_views_per_24h]
            if language:
                sql += " AND LOWER(c.language) = LOWER(?)"
                params.append(language)
            if is_short is not None:
                sql += " AND v.is_short = ?"
                params.append(1 if is_short else 0)
            sql += " ORDER BY v.outlier_score DESC, v.views_per_24h DESC"
            if max_channel_age_days is None:
                sql += " LIMIT ?"
                params.append(limit)

            rows = conn.execute(sql, params).fetchall()
            now = datetime.now(timezone.utc)
            items: list[dict[str, Any]] = []
            for r in rows:
                item = dict(r)
                ch_pub = item.get("channel_published_at")
                age_days: int | None = None
                if ch_pub:
                    try:
                        dt = datetime.fromisoformat(str(ch_pub).replace("Z", "+00:00"))
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=timezone.utc)
                        age_days = max(0, int((now - dt.astimezone(timezone.utc)).total_seconds() // 86400))
                    except ValueError:
                        age_days = None

                if max_channel_age_days is not None and (age_days is None or age_days > max_channel_age_days):
                    continue

                item["channel_age_days"] = age_days
                item["is_short"] = bool(item["is_short"])
                item["url"] = f"https://www.youtube.com/watch?v={item['video_id']}"
                item["view_to_sub_ratio"] = compute_view_to_sub_ratio(
                    int(item["view_count"] or 0),
                    int(item["subscriber_count"] or 0),
                )
                item["title_formula"] = classify_title_formula(str(item["title"]))
                items.append(item)
                if len(items) >= limit:
                    break

            return {"count": len(items), "items": items}
        finally:
            conn.close()

    @app.post("/api/jobs/from-video", dependencies=[Depends(verify_api_key)])
    def create_job_from_video(payload: CreateJobFromVideoRequest) -> dict[str, Any]:
        if not payload.video_id and not payload.url:
            raise HTTPException(status_code=400, detail="Provide either video_id or url")

        conn = _conn()
        try:
            now = utc_now_iso()
            video_id = payload.video_id
            url = payload.url
            title = ""
            channel_name = ""
            language = payload.language
            outlier_score = 0.0

            if video_id:
                row = conn.execute(
                    """
                    SELECT v.*, c.title AS channel_name, c.language AS ch_lang
                    FROM videos v
                    JOIN channels c ON c.channel_id = v.channel_id
                    WHERE v.video_id = ?
                    """,
                    (video_id,),
                ).fetchone()
                if row:
                    title = row["title"]
                    channel_name = row["channel_name"]
                    language = row["ch_lang"] or language
                    outlier_score = float(row["outlier_score"] or 0.0)
                    url = url or f"https://www.youtube.com/watch?v={video_id}"
                elif not url:
                    url = f"https://www.youtube.com/watch?v={video_id}"
            else:
                assert url is not None
                video_id = extract_youtube_video_id(url)
                title = f"Manual URL ({video_id})"
                channel_name = "Pending Scrape"

            # Prevent duplicate active jobs for the same video_id
            existing = conn.execute(
                """
                SELECT * FROM jobs
                WHERE video_id = ?
                  AND status IN ('NEW', 'NEED_SCRAPE', 'SCRAPING', 'READY_FOR_AGENT', 'APPROVED', 'RENDERING')
                ORDER BY id DESC LIMIT 1
                """,
                (video_id,),
            ).fetchone()
            if existing:
                return {**dict(existing), "duplicate": True}

            cur = conn.execute(
                """
                INSERT INTO jobs (
                    video_id, url, title, channel_name, language, outlier_score,
                    target_channel_id, status, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'NEED_SCRAPE', ?, ?, ?)
                """,
                (
                    video_id,
                    url,
                    title,
                    channel_name,
                    language,
                    outlier_score,
                    payload.target_channel_id,
                    payload.notes,
                    now,
                    now,
                ),
            )
            job_id = cur.lastrowid
            conn.commit()
            created = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return {**dict(created), "duplicate": False}
        finally:
            conn.close()

    @app.get("/api/jobs", dependencies=[Depends(verify_api_key)])
    def list_jobs(status: str | None = Query(default=None)) -> dict[str, Any]:
        conn = _conn()
        try:
            if status:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE status = ? ORDER BY updated_at DESC, id DESC",
                    (status,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM jobs ORDER BY updated_at DESC, id DESC").fetchall()
            items = [dict(r) for r in rows]
            return {"count": len(items), "items": items}
        finally:
            conn.close()

    @app.get("/api/jobs/{job_id}", dependencies=[Depends(verify_api_key)])
    def get_job(job_id: int) -> dict[str, Any]:
        conn = _conn()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found")
            data = dict(row)
            try:
                data["comments"] = json.loads(data.get("comments_json") or "[]")
            except json.JSONDecodeError:
                data["comments"] = []
            return data
        finally:
            conn.close()

    @app.patch("/api/jobs/{job_id}", dependencies=[Depends(verify_api_key)])
    def patch_job(job_id: int, payload: PatchJobRequest) -> dict[str, Any]:
        conn = _conn()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found")
            current = dict(row)

            new_target = payload.target_channel_id if payload.target_channel_id is not None else current["target_channel_id"]
            new_notes = payload.notes if payload.notes is not None else current["notes"]
            new_status = payload.status if payload.status is not None else current["status"]
            now = utc_now_iso()

            current["target_channel_id"] = new_target
            current["notes"] = new_notes
            current["status"] = new_status

            topic_brief_json = current.get("topic_brief_json") or ""
            if topic_brief_json or current.get("transcript_text"):
                brief = _build_topic_brief_payload(current)
                topic_brief_json = brief.model_dump_json(indent=2)

            conn.execute(
                """
                UPDATE jobs
                SET target_channel_id = ?, notes = ?, status = ?, topic_brief_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_target, new_notes, new_status, topic_brief_json, now, job_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(updated)
        finally:
            conn.close()

    @app.get("/api/jobs/{job_id}/topic-brief", dependencies=[Depends(verify_api_key)])
    def get_job_topic_brief(job_id: int) -> dict[str, Any]:
        conn = _conn()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found")
            brief = _build_topic_brief_payload(dict(row))
            return json.loads(brief.model_dump_json())
        finally:
            conn.close()

    @app.get("/api/seeds", dependencies=[Depends(verify_api_key)])
    def list_seeds() -> dict[str, Any]:
        conn = _conn()
        try:
            rows = conn.execute("SELECT * FROM seeds ORDER BY id DESC").fetchall()
            items = [{**dict(r), "enabled": bool(r["enabled"])} for r in rows]
            return {"count": len(items), "items": items}
        finally:
            conn.close()

    @app.post("/api/seeds", dependencies=[Depends(verify_api_key)])
    def create_seed(payload: CreateSeedRequest) -> dict[str, Any]:
        conn = _conn()
        try:
            now = utc_now_iso()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO seeds (kind, value, language, enabled, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (payload.kind, payload.value.strip(), payload.language.strip().lower(), int(payload.enabled), now),
                )
                seed_id = cur.lastrowid
                conn.commit()
            except Exception as exc:
                raise HTTPException(status_code=409, detail=f"Seed already exists or invalid: {exc}") from exc
            row = conn.execute("SELECT * FROM seeds WHERE id = ?", (seed_id,)).fetchone()
            return {**dict(row), "enabled": bool(row["enabled"])}
        finally:
            conn.close()

    @app.delete("/api/seeds/{seed_id}", dependencies=[Depends(verify_api_key)])
    def delete_seed(seed_id: int) -> dict[str, Any]:
        conn = _conn()
        try:
            cur = conn.execute("DELETE FROM seeds WHERE id = ?", (seed_id,))
            conn.commit()
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Seed not found")
            return {"deleted": True, "id": seed_id}
        finally:
            conn.close()

    @app.post("/api/harvester/run", dependencies=[Depends(verify_api_key)])
    def trigger_harvester_run() -> dict[str, Any]:
        return run_harvest_cycle(db_path=db_path)

    @app.get("/api/harvester/runs", dependencies=[Depends(verify_api_key)])
    def list_harvester_runs(limit: int = Query(default=10, ge=1, le=50)) -> dict[str, Any]:
        conn = _conn()
        try:
            rows = conn.execute(
                "SELECT * FROM harvester_runs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return {"items": [dict(r) for r in rows]}
        finally:
            conn.close()

    # ---------------- Local Worker Endpoints ----------------

    @app.get("/api/worker/next-scrape", dependencies=[Depends(verify_api_key)])
    def worker_next_scrape() -> dict[str, Any]:
        conn = _conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            now_dt = datetime.now(timezone.utc)
            now = now_dt.isoformat()
            stale_cutoff = (now_dt - timedelta(minutes=10)).isoformat()
            # Auto-recover jobs stuck in SCRAPING for more than 10 minutes
            conn.execute(
                """
                UPDATE jobs
                SET status = 'NEED_SCRAPE', updated_at = ?
                WHERE status = 'SCRAPING' AND updated_at < ?
                """,
                (now, stale_cutoff),
            )
            row = conn.execute(
                "SELECT * FROM jobs WHERE status = 'NEED_SCRAPE' ORDER BY id ASC LIMIT 1"
            ).fetchone()
            if not row:
                conn.commit()
                return {"job": None}
            conn.execute(
                "UPDATE jobs SET status = 'SCRAPING', updated_at = ? WHERE id = ?",
                (now, row["id"]),
            )
            conn.commit()
            locked = conn.execute("SELECT * FROM jobs WHERE id = ?", (row["id"],)).fetchone()
            return {"job": dict(locked)}
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @app.post("/api/worker/jobs/{job_id}/scrape-result", dependencies=[Depends(verify_api_key)])
    def worker_submit_scrape_result(job_id: int, payload: ScrapeResultRequest) -> dict[str, Any]:
        conn = _conn()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found")
            current = dict(row)
            now = utc_now_iso()

            if not payload.success:
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'FAILED', error_message = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (payload.error_message or "Scrape failed", now, job_id),
                )
                conn.commit()
                failed = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
                return dict(failed)

            title = payload.title or current["title"] or f"Video {current['video_id']}"
            channel_name = payload.channel_name or current["channel_name"] or "Unknown Channel"
            language = payload.language or current["language"] or "en"
            comments_json = json.dumps(payload.comments, ensure_ascii=False)

            merged = {
                **current,
                "title": title,
                "channel_name": channel_name,
                "language": language,
                "transcript_text": payload.transcript_text,
                "comments_json": comments_json,
            }
            brief = _build_topic_brief_payload(merged)
            topic_brief_json = brief.model_dump_json(indent=2)

            conn.execute(
                """
                UPDATE jobs
                SET title = ?, channel_name = ?, language = ?,
                    transcript_text = ?, comments_json = ?, topic_brief_json = ?,
                    status = 'READY_FOR_AGENT', error_message = '', updated_at = ?
                WHERE id = ?
                """,
                (
                    title,
                    channel_name,
                    language,
                    payload.transcript_text,
                    comments_json,
                    topic_brief_json,
                    now,
                    job_id,
                ),
            )
            conn.commit()
            done = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(done)
        finally:
            conn.close()

    return app


app = create_app()
