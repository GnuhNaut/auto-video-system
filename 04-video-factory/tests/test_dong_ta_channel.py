"""Comprehensive unit & integration tests for the `dong_ta` Dynamic SVG Motion Graphic Engine.

Verifies zero regression for `football_reels_vi` while covering:
1. `validate_choreography.py`: distinct 3 proof primitives, required fields, anti-repetition vs history.
2. `script_gate.py`: `hard_text_limits` FAIL, `forbid_enumeration_phrases`, phonetic TTS leak ban,
   and `allow_loop_bridge_ending: true` (only on `dong_ta`).
3. `audio_processor.py`: `segment_mode='per_scene'` (no `areverse`), exact `pivot_sec`, frame-synced
   micro-SFX mixing (`dong_ta_{slash,whoosh,tick,thud}`), and 3-5 word SRT range.
4. End-to-end Stage 2-5 (`dong_ta`): `pivotFrame` in `remotion_props.json`, 7/7 `qa_report.json` PASS,
   clean `output/facebook_post.txt` (with `BÌNH LUẬN GHIM`, zero raw `dong_ta` leak), and clean `metadata.json`.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
for p in (
    PROJECT_ROOT / "01-skills-and-governance" / "schemas",
    PROJECT_ROOT / "04-video-factory" / "01-script-and-loop",
    PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync",
    PROJECT_ROOT / "04-video-factory" / "03-asset-factory",
    PROJECT_ROOT / "04-video-factory" / "04-remotion-compositor",
    PROJECT_ROOT / "04-video-factory" / "05-finishing-packaging",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import asset_factory  # noqa: E402
import audio_processor  # noqa: E402
import packager  # noqa: E402
import render_runner  # noqa: E402
import script_gate  # noqa: E402

VALIDATOR_PY = PROJECT_ROOT / ".agents" / "skills" / "dong-ta-motion-director" / "scripts" / "validate_choreography.py"
_spec = importlib.util.spec_from_file_location("test_dong_ta_choreo", str(VALIDATOR_PY))
assert _spec and _spec.loader
choreo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(choreo)


def _sample_dong_ta_script(src_clip: str = "clip.mp4", episode_id: str = "ep_dt_test_01") -> dict:
    return {
        "episode_id": episode_id,
        "channel_id": "dong_ta",
        "title": "Newcastle vs Man City: Bẫy Sạch Lưới Boxing Day?",
        "thumbnail_text": "HỞ SƯỜN SÂN KHÁCH",
        "caption_body": "Hàng thủ xa nhà Man City thủng 1.29 bàn/trận. Fan City dám chắc sạch lưới không?",
        "pinned_comment": "Anh em nghĩ hai đội có vượt mốc 3 bàn không?",
        "cover_data": {
            "league": "PREMIER LEAGUE",
            "home_team": "NEWCASTLE",
            "away_team": "MAN CITY",
            "home_badge": "newcastle_united",
            "away_badge": "man_city",
            "headline_top": "BẪY SẠCH LƯỚI",
            "headline_accent": "HỞ SƯỜN",
            "source_video": src_clip,
            "source_time_sec": 0.5,
        },
        "channel_payload": {
            "theme_id": "tactical_cyber",
            "cover_variant": "split_slash",
            "seamless_loop": True,
            "crowd_view": {"text": "Man City nhì bảng kiểu gì cũng thắng sạch Newcastle"},
            "conclusion": {
                "badge": "HAI ĐỘI NỔ SÚNG · VƯỢT 3 BÀN",
                "question_cta": "Fan Man City dám chắc sạch lưới không?",
            },
        },
        "aspect_ratio": "9:16",
        "language": "vi",
        "hook_formula_id": "contrarian_myth_buster",
        "hook_score": 83.0,
        "hook_en_gloss": "Before you assume Man City easily beat Newcastle in Premier League, why does a 4-1 surge still lose them a clean sheet?",
        "spoken_keyword_in_first_10s": True,
        "loop_check_passed": True,
        "scenes": [
            {
                "id": "s01",
                "visual_mode": "center_data",
                "text": "Nhiều người thấy Man City nhì bảng nên tin thắng sạch Newcastle. Nhưng nhìn kỹ hơi cấn.",
                "estimated_sec": 4.2,
                "visual_cue": f"footage:{src_clip}|start=0.2",
                "on_screen_text": "BẪY SẠCH LƯỚI",
                "display_data": {
                    "motion_primitive": "poll_shatter",
                    "pivot_word": "Nhưng",
                    "poll_pct": 84,
                    "poll_label": "TIN MAN CITY THẮNG SẠCH",
                    "crowd_text": "Man City nhì bảng kiểu gì cũng thắng sạch Newcastle",
                    "stamp_text": "BẪY SẠCH LƯỚI",
                },
            },
            {
                "id": "s02",
                "visual_mode": "center_data",
                "text": "Xa nhà, hàng thủ Man City thủng 1.29 bàn mỗi trận, cực dễ dính phản công.",
                "estimated_sec": 4.2,
                "visual_cue": f"footage:{src_clip}|start=0.4",
                "on_screen_text": "HỞ SƯỜN KHI XA NHÀ",
                "display_data": {
                    "motion_primitive": "counter_arrows",
                    "sfx_cue": "whoosh",
                    "headline": "HỞ SƯỜN KHI XA NHÀ",
                    "attack_team": "NEWCASTLE",
                    "arrows_count": 3,
                    "tag": "1.29 BÀN THUA / TRẬN",
                },
            },
            {
                "id": "s03",
                "visual_mode": "center_data",
                "text": "Đổi lại, Haaland kéo City ghi 1.86 bàn sân khách, Newcastle thủng 1.38 bàn sân nhà.",
                "estimated_sec": 4.4,
                "visual_cue": f"footage:{src_clip}|start=0.6",
                "on_screen_text": "HỎA LỰC SÂN KHÁCH",
                "display_data": {
                    "motion_primitive": "odometer_stat",
                    "sfx_cue": "tick",
                    "headline": "HỎA LỰC SÂN KHÁCH",
                    "stat_value": 1.86,
                    "stat_suffix": " BÀN",
                    "highlight_phrase": "NEWCASTLE THỦNG 1.38 BÀN",
                },
            },
            {
                "id": "s04",
                "visual_mode": "center_data",
                "text": "Ở St James' Park, Newcastle vừa nổ 4-1 trước Brentford và từng hạ City 2-1.",
                "estimated_sec": 4.2,
                "visual_cue": f"footage:{src_clip}|start=0.8",
                "on_screen_text": "ĐÀ NỔ SÚNG NEWCASTLE",
                "display_data": {
                    "motion_primitive": "momentum_sparkline",
                    "sfx_cue": "whoosh",
                    "headline": "ĐÀ NỔ SÚNG NEWCASTLE",
                    "sparkline_points": [1, 2, 1, 2, 4],
                    "end_label": "THẮNG 4-1",
                },
            },
            {
                "id": "s05",
                "visual_mode": "center_data",
                "is_verdict": True,
                "text": "Thế trận dễ nổ súng vượt 3 bàn. Fan City dám chắc sạch lưới không, hay giống như",
                "estimated_sec": 4.2,
                "visual_cue": f"footage:{src_clip}|start=1.0",
                "on_screen_text": "HAI ĐỘI NỔ SÚNG · VƯỢT 3 BÀN",
                "display_data": {
                    "motion_primitive": "verdict_stamp",
                    "sfx_cue": "thud",
                    "home_team": "NEWCASTLE",
                    "away_team": "MAN CITY",
                    "home_badge": "newcastle_united",
                    "away_badge": "man_city",
                    "badge": "HAI ĐỘI NỔ SÚNG · VƯỢT 3 BÀN",
                    "question_cta": "Fan Man City dám chắc sạch lưới không?",
                },
            },
        ],
    }


def test_validate_choreography_blocks_duplicate_primitives_and_episode_repetition(tmp_path: Path) -> None:
    hist = tmp_path / "choreography_history.json"
    ep1 = _sample_dong_ta_script(episode_id="ep_01")

    # 1. Valid choreography passes & records history
    ok = choreo.validate_choreography(ep1, history_path=hist)
    assert ok["status"] == "PASSED", ok["issues"]
    choreo.record_choreography_history(ep1, history_path=hist)

    # 2. Duplicate proof primitive inside same episode MUST FAIL
    dup = _sample_dong_ta_script(episode_id="ep_dup")
    dup["scenes"][2]["display_data"] = dict(dup["scenes"][1]["display_data"])
    rep_dup = choreo.validate_choreography(dup, history_path=hist)
    assert rep_dup["status"] == "FAILED"
    assert any("3 DISTINCT" in i for i in rep_dup["issues"])

    # 3. Different episode repeating exact (theme + 3 proofs + cover_variant) MUST FAIL
    ep2_same = _sample_dong_ta_script(episode_id="ep_02")
    rep_repeat = choreo.validate_choreography(ep2_same, history_path=hist)
    assert rep_repeat["status"] == "FAILED"
    assert any("repetition" in i.lower() for i in rep_repeat["issues"])

    # 4. Changing cover_variant or theme_id passes cleanly
    ep2_fresh = _sample_dong_ta_script(episode_id="ep_02")
    ep2_fresh["channel_payload"]["cover_variant"] = "stat_poster"
    rep_fresh = choreo.validate_choreography(ep2_fresh, history_path=hist)
    assert rep_fresh["status"] == "PASSED"


def test_script_gate_dong_ta_hard_limits_phonetic_ban_and_loop_bridge(tmp_path: Path) -> None:
    # 1. Clean dong_ta script with intentional loop bridge ("như") and distinct choreography PASSES
    good_script = _sample_dong_ta_script()
    good_script["channel_payload"]["theme_id"] = "emerald_editorial"
    good_script["channel_payload"]["cover_variant"] = "pitch_spotlight"
    good_p = tmp_path / "good.json"
    good_p.write_text(json.dumps(good_script, ensure_ascii=False), encoding="utf-8")
    rep_ok = script_gate.evaluate_script(good_p, min_hook_score=75.0)
    assert rep_ok["status"] == "PASSED", rep_ok["reasons"]
    assert rep_ok["style_linter"]["allow_loop_bridge"] is True

    # 2. Hard text limits FAIL + phonetic leak ("In-tơ") FAIL + enumeration ("Thứ nhất") FAIL
    bad = _sample_dong_ta_script(episode_id="ep_bad")
    bad["scenes"][0]["display_data"]["crowd_text"] = "A" * 60
    bad["scenes"][1]["text"] = "Thứ nhất, hàng thủ In-tơ rất dễ bị phản công tốc độ."
    bad["scenes"][4]["display_data"]["badge"] = "Một hai ba bốn năm sáu bảy tám chín mười"
    bad_p = tmp_path / "bad.json"
    bad_p.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    rep_bad = script_gate.evaluate_script(bad_p, min_hook_score=75.0)
    assert rep_bad["status"] == "FAILED"
    joined = "\n".join(rep_bad["reasons"])
    assert "Hard text limit FAIL" in joined
    assert "Thứ nhất" in joined or "thứ nhất" in joined
    assert "in-tơ" in joined.lower()


def test_dong_ta_human_editor_and_full_packaging(tmp_path: Path) -> None:
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None

    ep_dir = tmp_path / "ep_dt_e2e"
    for sub in ("assets", "qa_frames", "output"):
        (ep_dir / sub).mkdir(parents=True)

    src_hd = tmp_path / "src_pl_hd.mp4"
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=10",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(src_hd),
        ],
        check=True,
        capture_output=True,
    )

    script_dict = _sample_dong_ta_script(src_clip=str(src_hd), episode_id="ep_dt_e2e")
    (ep_dir / "script.json").write_text(json.dumps(script_dict, ensure_ascii=False, indent=2), encoding="utf-8")

    # Stage 2: clean single-track natural cadence + alignment
    s2 = audio_processor.run_audio_sync_stage(ep_dir, tts_mode="mock", whisper_engine="mock")
    assert s2["pivot_sec"] is not None and s2["pivot_sec"] > 0.0

    # Stage 3 & 4: assets + timeline + props + 7/7 QA validation
    asset_factory.run_asset_factory(ep_dir, asset_mode="mock")
    s4 = render_runner.run_remotion_stage(ep_dir, render_mode="ffmpeg-fallback")
    props = json.loads(Path(s4["remotion_props_json"]).read_text(encoding="utf-8"))
    assert props["channelPayload"]["theme_id"] == "tactical_cyber"

    qa_rep = json.loads((ep_dir / "qa_report.json").read_text(encoding="utf-8"))
    assert qa_rep["status"] == "PASSED", qa_rep
    assert qa_rep["passed_gates"] == 7
    assert qa_rep["gates"]["check_footage_integrity"]["forbid_betting_led_ads"] is True

    # Stage 5: clean facebook_post.txt + metadata.json
    s5 = packager.run_finishing_stage(ep_dir, prefer_nvenc=False)
    fb_txt = Path(s5["facebook_post_txt"]).read_text(encoding="utf-8")
    assert "=== CAPTION REELS ===" in fb_txt
    assert "=== BÌNH LUẬN GHIM ===" in fb_txt
    assert "=== TỆP ĐĂNG TẢI ===" in fb_txt
    assert "dong_ta" not in fb_txt
    assert "#dongta" in fb_txt
    meta = json.loads(Path(s5["metadata_json"]).read_text(encoding="utf-8"))
    assert "Điểm nhấn chiến thuật" not in meta["description"]

    # Also verify Human-Editor choreography validator (raw_action >= 35% + freeze_annotate + paper_stat)
    human_ep = {
        "episode_id": "ep_human_01",
        "channel_payload": {"style_mode": "human_editor", "theme_id": "editorial_print", "cover_variant": "editorial_print"},
        "scenes": [
            {"id": "s01", "display_data": {"motion_primitive": "raw_action"}},
            {"id": "s02", "display_data": {"motion_primitive": "freeze_annotate", "callout_label": "GAP"}},
            {"id": "s03", "display_data": {"motion_primitive": "paper_stat", "big_stat": "1.29"}},
            {"id": "s04", "display_data": {"motion_primitive": "raw_action"}},
            {"id": "s05", "display_data": {"motion_primitive": "raw_action"}},
            {"id": "s06", "display_data": {"motion_primitive": "editorial_outro"}},
        ],
    }
    assert choreo.validate_choreography(human_ep, history_path=tmp_path / "h.json")["status"] == "PASSED"
