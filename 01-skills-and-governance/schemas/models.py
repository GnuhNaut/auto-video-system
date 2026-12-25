"""Core Pydantic v2 data contract schemas for auto-video-system."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class TopicComment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    author: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    likes: int = Field(default=0, ge=0)


class TopicBrief(BaseModel):
    """Schema 1: topic_brief.json — output of Research / Home-IP Worker for Content Strategist."""

    model_config = ConfigDict(extra="forbid")

    source_outlier_id: str = Field(..., min_length=1, description="Original YouTube video ID or outlier record ID.")
    url: HttpUrl = Field(..., description="Canonical URL of the source YouTube video.")
    title: str = Field(..., min_length=1)
    channel_name: str = Field(..., min_length=1)
    outlier_score: float = Field(..., ge=0.0, description="Multiple over the source channel's own median views.")
    language: str = Field(..., min_length=2, max_length=16, description="BCP-47 or ISO-639 language code (e.g. en, vi).")
    target_channel_id: str | None = Field(default=None, description="Target internal channel ID to produce for.")
    transcript_text: str = Field(default="", description="Extracted clean transcript text.")
    top_comments: list[TopicComment | str] = Field(default_factory=list, description="Top audience comments.")
    notes: str = Field(default="", description="Operator or strategist notes.")


class ScriptScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    visual_cue: str = Field(..., min_length=1)
    visual_mode: Literal["action", "center_data"] = Field(
        default="action",
        description="Layout mode: 'action' (full-bleed unobstructed footage) or 'center_data' (golden-zone motion graphic).",
    )
    shot_mood: str = Field(
        default="",
        description="Intended visual/emotional tone matching the narration (e.g. 'intense_attack', 'shot_on_target', 'verdict').",
    )
    is_verdict: bool = Field(
        default=False,
        description="Marks the score/verdict scene so audio synthesis can insert a crisp dramatic pause beforehand.",
    )
    on_screen_text: str | None = Field(default=None, description="Matches [ON SCREEN: ...] cue from yt-script.")
    display_data: dict[str, Any] | None = Field(
        default=None,
        description="Structured display payload consumed by channel broadcast templates (never visual_cue).",
    )
    sfx_tag: str | None = Field(default=None)
    estimated_sec: float = Field(..., gt=0.0)


class ScriptDocument(BaseModel):
    """Schema 2: script.json — structured episode script with hook & loop verification."""

    model_config = ConfigDict(extra="forbid")

    episode_id: str = Field(..., min_length=1)
    channel_id: str = Field(..., min_length=1)
    title: str = Field(default="", description="Video title paired with thumbnail_text for title.py linting.")
    thumbnail_text: str = Field(default="", description="Thumbnail overlay text (<= 4 words recommended).")
    caption_body: str = Field(default="", description="Natural 2-3 line Reels/social caption without internal channel_id.")
    pinned_comment: str = Field(default="", description="Natural audience discussion question for pinned comment.")
    cover_data: dict[str, Any] | None = Field(
        default=None,
        description="Dedicated cover metadata (league, home_team, away_team, home_badge, away_badge, home_color, away_color, headline_top, headline_accent, subhead).",
    )
    dossier_path: str = Field(
        default="",
        description="Path to 5-layer topic_dossier.json backing verified episode claims.",
    )
    channel_payload: dict[str, Any] | None = Field(
        default=None,
        description="Channel-specific structured payload (e.g. dong_ta theme_id, cover_variant, crowd_view, conclusion, seamless_loop).",
    )
    aspect_ratio: Literal["16:9", "9:16"]
    language: str = Field(..., min_length=2, max_length=16)
    hook_formula_id: str = Field(..., min_length=1, description="Formula ID from youtube-agent-skill hooks.json.")
    hook_score: float = Field(..., ge=0.0, le=100.0)
    hook_en_gloss: str | None = Field(
        default=None,
        description="Optional short English gloss of scene 1 hook (for Vietnamese scripts scored by hookscore.py).",
    )
    spoken_keyword_in_first_10s: bool = Field(
        default=True,
        description="Whether primary SEO keyword is spoken naturally in the first 5-10 seconds.",
    )
    loop_check_passed: bool = Field(..., description="2-way seamless loop check result (mandatory for 9:16).")
    scenes: list[ScriptScene] = Field(..., min_length=1)


class WordTiming(BaseModel):
    model_config = ConfigDict(extra="forbid")

    word: str = Field(..., min_length=1)
    start: float = Field(..., ge=0.0)
    end: float = Field(..., ge=0.0)


class AlignmentDocument(BaseModel):
    """Schema 3: alignment.json — word-level timestamps produced by WhisperX."""

    model_config = ConfigDict(extra="forbid")

    duration_sec: float = Field(..., gt=0.0)
    words: list[WordTiming] = Field(..., min_length=1)


class TimelineSceneTrack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scene_id: str = Field(..., min_length=1)
    start_frame: int = Field(..., ge=0)
    duration_frames: int = Field(..., gt=0)
    asset_path: str = Field(..., min_length=1)
    transition: str | None = Field(default=None)


class TimelineSubtitleTrack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1)
    start_frame: int = Field(..., ge=0)
    end_frame: int = Field(..., gt=0)


class TimelineSfxEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sfx_tag: str = Field(..., min_length=1)
    start_frame: int = Field(..., ge=0)
    volume_db: float = Field(default=-6.0)


class TimelineDocument(BaseModel):
    """Schema 4: timeline.json — master frame map consumed by Remotion compositor."""

    model_config = ConfigDict(extra="forbid")

    fps: int = Field(..., gt=0)
    width: int = Field(..., gt=0)
    height: int = Field(..., gt=0)
    total_frames: int = Field(..., gt=0)
    audio_path: str = Field(..., min_length=1)
    bgm_path: str | None = Field(default=None)
    scenes: list[TimelineSceneTrack] = Field(..., min_length=1)
    subtitles: list[TimelineSubtitleTrack] = Field(default_factory=list)
    sfx_events: list[TimelineSfxEvent] = Field(default_factory=list)


class AudioMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    integrated_lufs: float
    true_peak_dbtp: float
    duration_sec: float = Field(..., gt=0.0)
    metadata_stripped: bool = True


class AuditLogDocument(BaseModel):
    """Schema 5: audit_log.json — episode QA & diagnostic ledger for QA Auditor."""

    model_config = ConfigDict(extra="forbid")

    episode_id: str = Field(..., min_length=1)
    source_outlier_id: str = Field(..., min_length=1)
    hook_formula_id: str = Field(..., min_length=1)
    hook_score: float = Field(..., ge=0.0, le=100.0)
    title_thumb_lint_passed: bool
    loop_check_passed: bool
    visual_qa_flags: list[str] = Field(default_factory=list)
    audio_metrics: AudioMetrics


SCHEMA_REGISTRY: dict[str, type[BaseModel]] = {
    "topic_brief": TopicBrief,
    "script": ScriptDocument,
    "alignment": AlignmentDocument,
    "timeline": TimelineDocument,
    "audit_log": AuditLogDocument,
}
