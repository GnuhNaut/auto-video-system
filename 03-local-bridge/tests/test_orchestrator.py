"""Unit tests for 03-local-bridge/pipeline-orchestrator/orchestrator.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
ORCH_DIR = PROJECT_ROOT / "03-local-bridge" / "pipeline-orchestrator"
if str(ORCH_DIR) not in sys.path:
    sys.path.insert(0, str(ORCH_DIR))

import orchestrator  # noqa: E402


def _make_sample_brief(path: Path) -> Path:
    brief = {
        "source_outlier_id": "vid_sample_01",
        "url": "https://www.youtube.com/watch?v=vid_sample_01",
        "title": "Why 97% of New Channels Quit Before Video 30",
        "channel_name": "Signal Lab",
        "outlier_score": 8.4,
        "language": "en",
        "target_channel_id": "ch_template_001",
        "transcript_text": "Sample transcript.",
        "top_comments": [],
        "notes": "Test episode",
    }
    path.write_text(json.dumps(brief, indent=2), encoding="utf-8")
    return path


def _make_sample_script(path: Path) -> Path:
    script = {
        "episode_id": "ep_demo_01",
        "channel_id": "ch_template_001",
        "title": "Why 97% of New Channels Quit Before Video 30",
        "thumbnail_text": "STOP LEAKING",
        "aspect_ratio": "9:16",
        "language": "en",
        "hook_formula_id": "the-statistic",
        "hook_score": 78.0,
        "spoken_keyword_in_first_10s": True,
        "loop_check_passed": True,
        "scenes": [
            {
                "id": "s01",
                "text": "97% of you quit your channel before video 30 because you lose viewers at second 3.",
                "visual_cue": "97% stat card",
                "on_screen_text": "97% QUIT",
                "estimated_sec": 4.0,
            },
            {
                "id": "s02",
                "text": "Fix the first line before touching any edit, and see what happens when...",
                "visual_cue": "Retention graph",
                "on_screen_text": "FIX LINE 1",
                "estimated_sec": 4.0,
            },
        ],
    }
    path.write_text(json.dumps(script, indent=2), encoding="utf-8")
    return path


def test_orchestrator_init_run_stage1_stage2_and_stub_stage3(tmp_path: Path) -> None:
    brief_file = _make_sample_brief(tmp_path / "brief.json")
    ep_dir = orchestrator.init_episode(
        "ch_template_001",
        "ep_demo_01",
        str(brief_file),
        episodes_root=tmp_path / "episodes",
    )
    assert (ep_dir / "state.json").is_file()
    assert (ep_dir / "topic_brief.json").is_file()
    assert (ep_dir / "assets").is_dir()
    assert (ep_dir / "qa_frames").is_dir()
    assert (ep_dir / "output").is_dir()

    _make_sample_script(ep_dir / "script.json")

    state = orchestrator.run_pipeline(
        ep_dir,
        tts_mode="mock",
        whisper_engine="mock",
    )
    assert state["stages"]["01_script_gate"]["status"] == "DONE"
    assert state["stages"]["02_audio_sync"]["status"] == "DONE"
    assert state["stages"]["03_assets"]["status"] == "NOT_IMPLEMENTED_YET"
    assert (ep_dir / "script_gate_report.json").is_file()
    assert (ep_dir / "assets" / "voice_clean.wav").is_file()
    assert (ep_dir / "alignment.json").is_file()
    assert (ep_dir / "output" / "ep_demo_01.srt").is_file()


def test_orchestrator_fails_cleanly_when_script_missing_and_resumes(tmp_path: Path) -> None:
    brief_file = _make_sample_brief(tmp_path / "brief.json")
    ep_dir = orchestrator.init_episode(
        "ch_template_001",
        "ep_demo_02",
        str(brief_file),
        episodes_root=tmp_path / "episodes",
    )

    state_fail = orchestrator.run_pipeline(ep_dir, tts_mode="mock", whisper_engine="mock")
    assert state_fail["stages"]["01_script_gate"]["status"] == "FAILED"

    # Now add script.json and resume
    _make_sample_script(ep_dir / "script.json")
    state_ok = orchestrator.run_pipeline(ep_dir, resume=True, tts_mode="mock", whisper_engine="mock")
    assert state_ok["stages"]["01_script_gate"]["status"] == "DONE"
    assert state_ok["stages"]["02_audio_sync"]["status"] == "DONE"
