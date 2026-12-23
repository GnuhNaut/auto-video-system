"""Unit tests for the 5 core Pydantic v2 schemas."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

SCHEMAS_DIR = Path(__file__).resolve().parent.parent
if str(SCHEMAS_DIR) not in sys.path:
    sys.path.insert(0, str(SCHEMAS_DIR))

from export_schemas import export_all  # noqa: E402
from models import (  # noqa: E402
    AlignmentDocument,
    AuditLogDocument,
    ScriptDocument,
    TimelineDocument,
    TopicBrief,
)


def test_topic_brief_valid_and_missing_required() -> None:
    brief = TopicBrief(
        source_outlier_id="dQw4w9WgXcQ",
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        title="How 1 Channel Hit 500k Views",
        channel_name="Creator Lab",
        outlier_score=4.2,
        language="en",
        target_channel_id="ch_en_01",
        transcript_text="Sample transcript text.",
        top_comments=["Great breakdown!"],
        notes="Strong curiosity gap.",
    )
    assert brief.outlier_score == 4.2

    with pytest.raises(ValidationError):
        TopicBrief(
            source_outlier_id="abc",
            url="https://www.youtube.com/watch?v=abc",
            # missing title, channel_name, outlier_score, language
        )


def test_script_document_valid_and_invalid_aspect_ratio() -> None:
    doc = ScriptDocument(
        episode_id="ep_001",
        channel_id="ch_vi_01",
        title="97% Kênh Mới Bỏ Cuộc Trước Video 30",
        thumbnail_text="ĐỪNG BỎ CUỘC",
        aspect_ratio="9:16",
        language="vi",
        hook_formula_id="the-statistic",
        hook_score=81.5,
        spoken_keyword_in_first_10s=True,
        loop_check_passed=True,
        scenes=[
            {
                "id": "s01",
                "text": "97% kênh mới bỏ cuộc trước video thứ 30.",
                "visual_cue": "Minimal dark stat card 97%",
                "on_screen_text": "97% BỎ CUỘC",
                "sfx_tag": "whoosh_soft",
                "estimated_sec": 3.5,
            }
        ],
    )
    assert len(doc.scenes) == 1
    assert doc.scenes[0].on_screen_text == "97% BỎ CUỘC"
    assert doc.spoken_keyword_in_first_10s is True

    with pytest.raises(ValidationError):
        ScriptDocument(
            episode_id="ep_001",
            channel_id="ch_vi_01",
            aspect_ratio="4:3",
            language="vi",
            hook_formula_id="the-statistic",
            hook_score=80.0,
            loop_check_passed=True,
            scenes=[],
        )


def test_alignment_document_valid_and_missing_words() -> None:
    doc = AlignmentDocument(
        duration_sec=12.4,
        words=[{"word": "Hello", "start": 0.0, "end": 0.42}],
    )
    assert doc.words[0].word == "Hello"

    with pytest.raises(ValidationError):
        AlignmentDocument(duration_sec=10.0, words=[])


def test_timeline_document_valid_and_missing_audio() -> None:
    doc = TimelineDocument(
        fps=30,
        width=1080,
        height=1920,
        total_frames=900,
        audio_path="_runtime/episodes/ep_001/voice.wav",
        bgm_path="_runtime/media-library/bgm/chill.mp3",
        scenes=[
            {
                "scene_id": "s01",
                "start_frame": 0,
                "duration_frames": 90,
                "asset_path": "_runtime/episodes/ep_001/s01.png",
            }
        ],
        subtitles=[{"text": "Hello world", "start_frame": 0, "end_frame": 45}],
        sfx_events=[{"sfx_tag": "pop", "start_frame": 10, "volume_db": -8.0}],
    )
    assert doc.total_frames == 900

    with pytest.raises(ValidationError):
        TimelineDocument(
            fps=30,
            width=1080,
            height=1920,
            total_frames=900,
            # missing audio_path and scenes
        )


def test_audit_log_document_valid_and_missing_metrics() -> None:
    doc = AuditLogDocument(
        episode_id="ep_001",
        source_outlier_id="dQw4w9WgXcQ",
        hook_formula_id="the-statistic",
        hook_score=78.0,
        title_thumb_lint_passed=True,
        loop_check_passed=True,
        visual_qa_flags=[],
        audio_metrics={
            "integrated_lufs": -14.0,
            "true_peak_dbtp": -1.2,
            "duration_sec": 45.2,
            "metadata_stripped": True,
        },
    )
    assert doc.audio_metrics.integrated_lufs == -14.0

    with pytest.raises(ValidationError):
        AuditLogDocument(
            episode_id="ep_001",
            source_outlier_id="dQw4w9WgXcQ",
            hook_formula_id="the-statistic",
            hook_score=78.0,
            title_thumb_lint_passed=True,
            loop_check_passed=True,
        )


def test_export_static_json_schemas(tmp_path: Path) -> None:
    written = export_all(tmp_path)
    assert len(written) == 5
    names = sorted(p.name for p in written)
    assert names == [
        "alignment.schema.json",
        "audit_log.schema.json",
        "script.schema.json",
        "timeline.schema.json",
        "topic_brief.schema.json",
    ]
    for path in written:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        assert "properties" in parsed
