"""Unit tests for 04-video-factory/01-script-and-loop/script_gate.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT_GATE_DIR = PROJECT_ROOT / "04-video-factory" / "01-script-and-loop"
if str(SCRIPT_GATE_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_GATE_DIR))

import script_gate  # noqa: E402


def _write_script(path: Path, overrides: dict | None = None) -> Path:
    payload = {
        "episode_id": "ep_test_01",
        "channel_id": "ch_en_01",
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
                "visual_cue": "High-contrast 97% stat card",
                "on_screen_text": "97% QUIT EARLY",
                "estimated_sec": 4.0,
            },
            {
                "id": "s02",
                "text": "Fix the first line before editing anything else, and watch what happens when...",
                "visual_cue": "Retention graph jumping up",
                "on_screen_text": "FIX LINE 1",
                "estimated_sec": 4.5,
            },
        ],
    }
    if overrides:
        payload.update(overrides)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_script_gate_passes_strong_short(tmp_path: Path) -> None:
    script_file = _write_script(tmp_path / "script.json")
    report = script_gate.evaluate_script(script_file, min_hook_score=55.0)
    assert report["status"] == "PASSED", f"Unexpected failure: {report['reasons']}"
    assert (tmp_path / "script_gate_report.json").is_file()
    assert report["hook_result"]["verdict"] >= 55
    assert report["loop_check"]["passed"] is True


def test_script_gate_catches_duplicate_thumb_and_broken_loop(tmp_path: Path) -> None:
    script_file = _write_script(
        tmp_path / "script.json",
        {
            "title": "Why New Channels Quit Early",
            "thumbnail_text": "Channels Quit Early Now Today",
            "scenes": [
                {
                    "id": "s01",
                    "text": "And that is why channels fail.",
                    "visual_cue": "Card",
                    "estimated_sec": 3.0,
                },
                {
                    "id": "s02",
                    "text": "Thanks for watching and subscribe for more!",
                    "visual_cue": "Outro",
                    "estimated_sec": 3.0,
                },
            ],
        },
    )
    report = script_gate.evaluate_script(script_file, min_hook_score=55.0)
    assert report["status"] == "FAILED"
    joined = "\n".join(report["reasons"]).lower()
    assert "duplicate" in joined
    assert "dependent connector" in joined
    assert "traditional outro" in joined


def test_script_gate_vietnamese_gloss_warning_and_seo_flag(tmp_path: Path) -> None:
    # 1. Vietnamese without hook_en_gloss -> warning instead of false-positive English regex block
    s_warn = _write_script(
        tmp_path / "script_vi_warn.json",
        {
            "language": "vi",
            "title": "Bi Mat 3 Giay Mo Dau Khien Video Tang View",
            "thumbnail_text": "DUNG LUOT QUA",
            "scenes": [
                {
                    "id": "s01",
                    "text": "97% kênh mới bỏ cuộc trước video thứ 30 vì mở đầu quá yếu.",
                    "visual_cue": "Card",
                    "estimated_sec": 3.5,
                },
                {
                    "id": "s02",
                    "text": "Sửa ngay câu đầu tiên trước khi cắt ghép hiệu ứng khác.",
                    "visual_cue": "Card 2",
                    "estimated_sec": 3.5,
                },
            ],
        },
    )
    rep_warn = script_gate.evaluate_script(s_warn, min_hook_score=55.0)
    assert rep_warn["status"] == "PASSED"
    assert len(rep_warn["warnings"]) >= 1

    # 2. Vietnamese WITH hook_en_gloss and spoken_keyword_in_first_10s=False -> scores gloss & flags SEO
    s_gloss = _write_script(
        tmp_path / "script_vi_gloss.json",
        {
            "language": "vi",
            "title": "Bi Mat 3 Giay Mo Dau Khien Video Tang View",
            "thumbnail_text": "DUNG LUOT QUA",
            "hook_en_gloss": "97% of you quit your channel before video 30 because you lose viewers at second 3.",
            "spoken_keyword_in_first_10s": False,
        },
    )
    rep_gloss = script_gate.evaluate_script(s_gloss, min_hook_score=55.0)
    assert rep_gloss["hook_input_source"] == "hook_en_gloss"
    assert rep_gloss["hook_result"]["verdict"] >= 55
    assert rep_gloss["status"] == "FAILED"
    assert any("spoken_keyword_in_first_10s" in r for r in rep_gloss["reasons"])


def test_script_gate_blocks_football_banned_words(tmp_path: Path) -> None:
    # Create isolated channel seo-template.json with football policy banned_words
    ch_dir = tmp_path / "01-skills-and-governance" / "channels" / "football_reels_vi"
    ch_dir.mkdir(parents=True)
    (ch_dir / "seo-template.json").write_text(
        json.dumps(
            {
                "channel_id": "football_reels_vi",
                "banned_words": [
                    "kèo",
                    "nhà cái",
                    "cá độ",
                    "tài xỉu",
                    "handicap",
                    "kèo chấp",
                    "xuống tiền",
                    "tất tay",
                    "bóng rung",
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 1. Script containing banned words in title, thumbnail, and spoken text -> FAILED
    s_bad = _write_script(
        tmp_path / "script_bad.json",
        {
            "channel_id": "football_reels_vi",
            "language": "vi",
            "title": "Soi kèo chấp CAHN tối nay cực chuẩn",
            "thumbnail_text": "TẤT TAY",
            "hook_en_gloss": "97% of you quit your channel before video 30 because you lose viewers at second 3.",
            "scenes": [
                {
                    "id": "s01",
                    "text": "Hôm nay nhà cái ra mức tài xỉu rất đáng chú ý cho trận này.",
                    "visual_cue": "Card",
                    "estimated_sec": 3.5,
                },
                {
                    "id": "s02",
                    "text": "Theo dõi phân tích chiến thuật ở cuối trận để biết câu trả lời.",
                    "visual_cue": "Card 2",
                    "estimated_sec": 3.5,
                },
            ],
        },
    )
    rep_bad = script_gate.evaluate_script(s_bad, min_hook_score=55.0, project_root=tmp_path)
    assert rep_bad["status"] == "FAILED"
    assert rep_bad["banned_words_check"]["passed"] is False
    found_words = {m["word"] for m in rep_bad["banned_words_check"]["matches"]}
    assert {"kèo", "kèo chấp", "tất tay", "nhà cái", "tài xỉu"}.issubset(found_words)

    # 2. Clean football analysis script -> PASSED
    s_ok = _write_script(
        tmp_path / "script_ok.json",
        {
            "channel_id": "football_reels_vi",
            "language": "vi",
            "title": "CAHN buộc thắng 5 bàn trước Bắc Ninh để lấy ngôi đầu",
            "thumbnail_text": "SOI CHIẾN THUẬT",
            "hook_en_gloss": "97% of you quit your channel before video 30 because you lose viewers at second 3.",
            "scenes": [
                {
                    "id": "s01",
                    "text": "CAHN phải thắng cách biệt 5 bàn trước Bắc Ninh mới vượt được Nam Định.",
                    "visual_cue": "Card",
                    "estimated_sec": 3.5,
                },
                {
                    "id": "s02",
                    "text": "Áp lực bàn thắng sân khách chính là lý do khiến trận đấu này căng thẳng.",
                    "visual_cue": "Card 2",
                    "estimated_sec": 3.5,
                },
            ],
        },
    )
    rep_ok = script_gate.evaluate_script(s_ok, min_hook_score=55.0, project_root=tmp_path)
    assert rep_ok["banned_words_check"]["passed"] is True
    assert rep_ok["status"] == "PASSED", f"Unexpected failure: {rep_ok['reasons']}"
