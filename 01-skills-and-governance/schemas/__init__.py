"""Pydantic v2 schema package for auto-video-system."""

from .models import (
    SCHEMA_REGISTRY,
    AlignmentDocument,
    AudioMetrics,
    AuditLogDocument,
    ScriptDocument,
    ScriptScene,
    TimelineDocument,
    TimelineSceneTrack,
    TimelineSfxEvent,
    TimelineSubtitleTrack,
    TopicBrief,
    TopicComment,
    WordTiming,
)

__all__ = [
    "SCHEMA_REGISTRY",
    "AlignmentDocument",
    "AudioMetrics",
    "AuditLogDocument",
    "ScriptDocument",
    "ScriptScene",
    "TimelineDocument",
    "TimelineSceneTrack",
    "TimelineSfxEvent",
    "TimelineSubtitleTrack",
    "TopicBrief",
    "TopicComment",
    "WordTiming",
]
