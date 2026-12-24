"""Integration tests for Stages 3, 4, and 5 (Asset Factory, Remotion/FFmpeg fallback, Packager)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
for rel in (
    "04-video-factory/02-audio-and-sync",
    "04-video-factory/03-asset-factory",
    "04-video-factory/04-remotion-compositor",
    "04-video-factory/05-finishing-packaging",
):
    p = str(PROJECT_ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

import asset_factory  # noqa: E402
import audio_processor  # noqa: E402
import packager  # noqa: E402
import render_runner  # noqa: E402


def test_slugify_vietnamese_title() -> None:
    assert packager.slugify_title("Bí Mật Hook 3 Giây Đỉnh Cao!") == "bi-mat-hook-3-giay-dinh-cao"


def test_stages_3_to_5_with_all_asset_routes_and_real_ffmpeg(tmp_path: Path) -> None:
    ep_dir = tmp_path / "ep_s345"
    (ep_dir / "assets").mkdir(parents=True)
    (ep_dir / "qa_frames").mkdir(parents=True)
    (ep_dir / "output").mkdir(parents=True)

    # Create a tiny real source mp4 clip to test `footage:` slicing (-an)
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None
    src_clip = tmp_path / "src_footage.mp4"
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "color=c=0x223344:s=320x180:r=24:d=5",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(src_clip),
        ],
        check=True,
        capture_output=True,
    )

    script_payload = {
        "episode_id": "ep_s345",
        "channel_id": "ch_template_001",
        "title": "Bí Mật Hook 3 Giây",
        "thumbnail_text": "STOP LEAKING",
        "aspect_ratio": "16:9",
        "language": "en",
        "hook_formula_id": "the-statistic",
        "hook_score": 80.0,
        "spoken_keyword_in_first_10s": True,
        "loop_check_passed": True,
        "scenes": [
            {
                "id": "s01",
                "text": "97% of channels quit before video 30 because opening lines repeat titles.",
                "visual_cue": "motion_card: 97% quit rate stat card",
                "on_screen_text": "97% QUIT",
                "sfx_tag": "whoosh",
                "estimated_sec": 3.5,
            },
            {
                "id": "s02",
                "text": "Visual identity starts with flat editorial contrast and clean typography.",
                "visual_cue": "comfyui: minimalist dark desk flat editorial illustration",
                "on_screen_text": "BRAND DNA",
                "estimated_sec": 3.5,
            },
            {
                "id": "s03",
                "text": "Short transformed clips keep viewers engaged without reused content flags.",
                "visual_cue": f"footage:{src_clip}",
                "on_screen_text": "CLEAN CUTS",
                "estimated_sec": 3.5,
            },
        ],
    }
    (ep_dir / "script.json").write_text(json.dumps(script_payload, indent=2), encoding="utf-8")

    # Stage 2 (audio + alignment + srt)
    audio_processor.run_audio_sync_stage(ep_dir, tts_mode="mock", whisper_engine="mock")

    # Stage 3 (asset factory covering motion_card, comfyui mock PNG, footage FFmpeg slice)
    s3 = asset_factory.run_asset_factory(ep_dir, asset_mode="mock")
    assert s3["scene_count"] == 3
    assert s3["scenes"]["s01"]["asset_type"] == "motion_card"
    assert s3["scenes"]["s02"]["asset_type"] == "image"
    assert Path(s3["scenes"]["s02"]["asset_path"]).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert s3["scenes"]["s03"]["asset_type"] == "footage"
    assert Path(s3["scenes"]["s03"]["asset_path"]).is_file()

    # Stage 4 (timeline_builder + ffmpeg-fallback render + 4 QA frames)
    s4 = render_runner.run_remotion_stage(ep_dir, render_mode="ffmpeg-fallback")
    assert Path(s4["timeline_json"]).is_file()
    assert Path(s4["raw_video_mp4"]).is_file()
    assert len(s4["qa_frames"]) == 4
    for qf in s4["qa_frames"]:
        assert Path(qf).is_file()

    # Stage 5 (packager with real FFmpeg mux + -map_metadata -1 + SEO metadata + audit_log.json)
    s5 = packager.run_finishing_stage(ep_dir)
    assert s5["slug"] == "bi-mat-hook-3-giay"
    assert Path(s5["video_mp4"]).is_file()
    assert Path(s5["thumbnail_png"]).is_file()
    assert Path(s5["srt_path"]).is_file()
    assert Path(s5["metadata_json"]).is_file()
    assert Path(s5["audit_log_json"]).is_file()

    meta = json.loads(Path(s5["metadata_json"]).read_text(encoding="utf-8"))
    assert 3 <= len(meta["hashtags"]) <= 5
    assert meta["metadata_stripped"] is True

    # Verify no duplicate .srt in output/ (only <slug>.srt remains)
    srt_files = list((ep_dir / "output").glob("*.srt"))
    assert [p.name for p in srt_files] == ["bi-mat-hook-3-giay.srt"]


def test_local_asset_server_and_remotion_props_no_file_uri(tmp_path: Path) -> None:
    ep_dir = tmp_path / "ep_http"
    assets_dir = ep_dir / "assets"
    fonts_dir = tmp_path / "fonts"
    assets_dir.mkdir(parents=True)
    fonts_dir.mkdir(parents=True)

    img = assets_dir / "s01.png"
    asset_factory.write_flat_brand_png(img, width=64, height=64)
    font = fonts_dir / "BeVietnamPro.ttf"
    font.write_bytes(b"FAKE_TTF_DATA")

    (ep_dir / "assets_manifest.json").write_text(
        json.dumps(
            {
                "scenes": {
                    "s01": {
                        "scene_id": "s01",
                        "asset_type": "image",
                        "asset_path": str(img),
                        "metadata": {"headline": "Test"},
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with render_runner.LocalAssetServer(assets_dir, fonts_dir) as srv:
        assert srv.base_url.startswith("http://127.0.0.1:")
        props_path = render_runner._write_remotion_props(
            ep_dir,
            {"fps": 30, "width": 1080, "height": 1920, "total_frames": 90, "audio_path": "", "scenes": [], "subtitles": [], "sfx_events": []},
            {"channel_id": "ch_template_001"},
            asset_base_url=srv.base_url,
            fonts_dir=fonts_dir,
        )
        raw_text = props_path.read_text(encoding="utf-8")
        assert "file:///" not in raw_text
        props = json.loads(raw_text)
        media_url = props["sceneCards"]["s01"]["media_src"]
        assert media_url == f"{srv.base_url}/assets/s01.png"
        assert props["fontUrls"] == [{"family": "BeVietnamPro", "url": f"{srv.base_url}/fonts/BeVietnamPro.ttf"}]

        # Verify HTTP GET returns actual bytes for both /assets/ and /fonts/
        with urllib.request.urlopen(media_url, timeout=5) as resp:
            assert resp.status == 200
            assert resp.read()[:8] == b"\x89PNG\r\n\x1a\n"
        with urllib.request.urlopen(props["fontUrls"][0]["url"], timeout=5) as resp:
            assert resp.status == 200
            assert resp.read() == b"FAKE_TTF_DATA"


def test_packager_mixes_real_sfx_and_filters_invalid_chapters(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. Verify _run_official_chapters returns [] when valid=False
    fake_srt = tmp_path / "dummy.srt"
    fake_srt.write_text("1\n00:00:00,000 --> 00:00:02,000\nHi\n", encoding="utf-8")
    fake_proc = MagicMock()
    fake_proc.returncode = 0
    fake_proc.stdout = json.dumps({"valid": False, "chapters": [{"label": "0:00", "draft_title": "Bad"}]})
    monkeypatch.setattr(packager.subprocess, "run", lambda *a, **kw: fake_proc)
    assert packager._run_official_chapters(fake_srt) == []
    monkeypatch.undo()

    # 2. Verify real FFmpeg mux with sfx_events WAV file succeeds
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None
    raw_vid = tmp_path / "raw.mp4"
    voice_wav = tmp_path / "voice.wav"
    sfx_wav = tmp_path / "pop.wav"
    out_mp4 = tmp_path / "final_sfx.mp4"

    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "color=c=0x121417:s=320x180:r=30:d=3",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(raw_vid),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=3",
            "-ar", "48000", "-ac", "2", str(voice_wav),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "sine=frequency=880:duration=0.3",
            "-ar", "48000", "-ac", "2", str(sfx_wav),
        ],
        check=True,
        capture_output=True,
    )

    codec = packager.mux_final_video(
        raw_vid,
        voice_wav,
        out_mp4,
        sfx_events=[{"sfx_tag": str(sfx_wav), "start_frame": 30, "volume_db": -6.0}],
        fps=30,
        prefer_nvenc=False,
    )
    assert codec == "libx264"
    assert out_mp4.is_file() and out_mp4.stat().st_size > 0


def test_production_qa_gate_blocks_english_tech_leak_and_missing_footage(tmp_path: Path) -> None:
    # 1. Blocks leaked English tech phrase or hex color on Vietnamese channel
    bad_vi_props = {
        "brandDna": {"channel_id": "ch_vi_test", "language": "vi"},
        "timeline": {"scenes": [], "subtitles": [{"text": "flat editorial chyron #0F131A", "start_frame": 0, "end_frame": 30}]},
        "sceneCards": {
            "s01": {
                "scene_id": "s01",
                "asset_type": "motion_card",
                "headline": "OPTA DESK CALLOUT",
                "body_hint": "",
                "display_data": {"card_type": "matchup_hero", "venue": "split metric badge"},
            }
        },
    }
    with pytest.raises(RuntimeError, match="Production QA Gate FAILED"):
        render_runner.validate_production_qa(tmp_path, bad_vi_props)

    # 2. Blocks non-footage scene on football_reels_vi
    bad_football_props = {
        "brandDna": {"channel_id": "football_reels_vi", "language": "vi"},
        "timeline": {
            "scenes": [{"scene_id": "s01", "start_frame": 0, "duration_frames": 90, "asset_path": str(tmp_path / "s01_card.json")}],
            "subtitles": [{"text": "CAHN thắng 3-1", "start_frame": 0, "end_frame": 90}],
        },
        "sceneCards": {
            "s01": {"scene_id": "s01", "asset_type": "motion_card", "headline": "CAHN 3-1", "body_hint": ""}
        },
    }
    with pytest.raises(RuntimeError, match="must be 'footage'"):
        render_runner.validate_production_qa(tmp_path, bad_football_props)

    # 3. Passes cleanly when football_reels_vi has real MP4 footage & clean Vietnamese text
    mp4 = tmp_path / "s01.mp4"
    mp4.write_bytes(b"\x00" * 4096)
    good_props = {
        "brandDna": {"channel_id": "football_reels_vi", "language": "vi"},
        "timeline": {
            "scenes": [{"scene_id": "s01", "start_frame": 0, "duration_frames": 90, "asset_path": str(mp4)}],
            "subtitles": [{"text": "CAHN thắng 3-1 trước Bắc Ninh", "start_frame": 0, "end_frame": 90}],
        },
        "sceneCards": {
            "s01": {
                "scene_id": "s01",
                "asset_type": "footage",
                "headline": "DỰ ĐOÁN: CAHN 3-1 BẮC NINH",
                "body_hint": "",
                "display_data": {"card_type": "score_prediction", "verdict": "ĐỦ 3 ĐIỂM · LỠ NGÔI ĐẦU"},
            }
        },
    }
    render_runner.validate_production_qa(tmp_path, good_props)


def test_parse_footage_spec_and_asset_factory_never_leaks_visual_cue(tmp_path: Path) -> None:
    src, st, dur = asset_factory.parse_footage_spec(r"C:\clips\match.mp4|start=12.5|duration=6")
    assert src == r"C:\clips\match.mp4"
    assert st == 12.5
    assert dur == 6.0

    yt_src, yt_st, yt_dur = asset_factory.parse_footage_spec("ytsearch:CAHN highlight|start=30")
    assert yt_src == "ytsearch:CAHN highlight"
    assert yt_st == 30.0
    assert yt_dur is None

    ep = tmp_path / "ep_clean_hint"
    (ep / "assets").mkdir(parents=True)
    (ep / "script.json").write_text(
        json.dumps(
            {
                "episode_id": "ep_clean_hint",
                "channel_id": "ch_template_001",
                "title": "Test Clean Hint",
                "thumbnail_text": "CLEAN CARD",
                "pinned_comment": "Anh em dự đoán tỷ số nào?",
                "aspect_ratio": "9:16",
                "language": "vi",
                "hook_formula_id": "the-question",
                "hook_score": 80.0,
                "spoken_keyword_in_first_10s": True,
                "loop_check_passed": True,
                "scenes": [
                    {
                        "id": "s01",
                        "text": "Câu kiểm tra không rò rỉ mô tả kỹ thuật.",
                        "visual_cue": "Flat editorial chyron with #0F131A callout badge",
                        "on_screen_text": "TIÊU ĐỀ SẠCH",
                        "display_data": {"card_type": "matchup_hero", "venue": "SVĐ HÀNG ĐẪY"},
                        "estimated_sec": 4.0,
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    res = asset_factory.run_asset_factory(ep, asset_mode="mock")
    card_data = json.loads(Path(res["scenes"]["s01"]["asset_path"]).read_text(encoding="utf-8"))
    assert card_data["body_hint"] == ""
    assert card_data["headline"] == "TIÊU ĐỀ SẠCH"
    assert card_data["display_data"]["venue"] == "SVĐ HÀNG ĐẪY"


def test_dedicated_football_cover_and_facebook_post_pack(tmp_path: Path) -> None:
    """Verify FootballCover props/fallback cover extraction, final subtitle lock, and clean facebook_post.txt."""
    import hashlib

    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None

    ep_dir = tmp_path / "ep_fb_cover"
    for sub in ("assets", "qa_frames", "output"):
        (ep_dir / sub).mkdir(parents=True)

    src_clip = tmp_path / "src_match.mp4"
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=10",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(src_clip),
        ],
        check=True,
        capture_output=True,
    )

    script_payload = {
        "episode_id": "ep_fb_cover",
        "channel_id": "football_reels_vi",
        "title": "CAHN vs Bắc Ninh: 4-0 vẫn kém Nam Định?",
        "thumbnail_text": "CẦN 5 BÀN",
        "caption_body": "Đám đông tưởng thắng là lên đỉnh, nhưng 4-0 vẫn xếp nhì.\nChốt kịch bản CAHN thắng 3-1 tại Hàng Đẫy.",
        "pinned_comment": "Anh em dự đoán CAHN thắng cách biệt mấy bàn tối nay?",
        "cover_data": {
            "league": "V-LEAGUE",
            "matchup": "CAHN vs BẮC NINH",
            "subhead": "BẪY ĐUA NGÔI ĐẦU",
            "source_scene_id": "s01",
            "frame_offset_sec": 0.5,
        },
        "aspect_ratio": "9:16",
        "language": "vi",
        "hook_formula_id": "the-question",
        "hook_score": 83.0,
        "spoken_keyword_in_first_10s": True,
        "loop_check_passed": True,
        "scenes": [
            {
                "id": "s01",
                "text": "Đám đông tin CAHN dễ lấy ngôi đầu trước Bắc Ninh nhưng thắng 4-0 vẫn xếp nhì.",
                "visual_cue": f"footage:{src_clip}|start=0.2|duration=3.5",
                "on_screen_text": "THẮNG 4-0 VẪN XẾP NHÌ",
                "display_data": {"card_type": "matchup_pill", "home_team": "CAHN", "away_team": "BẮC NINH"},
                "estimated_sec": 3.5,
            },
            {
                "id": "s02",
                "text": "Chốt tỷ số CAHN thắng 3-1 ăn đủ 3 điểm nhưng hụt cách biệt ngôi đầu.",
                "visual_cue": f"footage:{src_clip}|start=0.5|duration=3.5",
                "on_screen_text": "CHỐT: CAHN 3-1 BẮC NINH",
                "display_data": {"card_type": "score_stamp", "home_score": 3, "away_score": 1},
                "estimated_sec": 3.5,
            },
        ],
    }
    (ep_dir / "script.json").write_text(json.dumps(script_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    audio_processor.run_audio_sync_stage(ep_dir, tts_mode="mock", whisper_engine="mock")
    asset_factory.run_asset_factory(ep_dir, asset_mode="mock")
    s4 = render_runner.run_remotion_stage(ep_dir, render_mode="ffmpeg-fallback")

    # Verify timeline locks final subtitle end_frame to total_frames
    tl = json.loads(Path(s4["timeline_json"]).read_text(encoding="utf-8"))
    assert tl["subtitles"][-1]["end_frame"] == tl["total_frames"]

    # Verify FootballCover props & extracted cover_bg.png / cover_final.png
    props = json.loads(Path(s4["remotion_props_json"]).read_text(encoding="utf-8"))
    assert props["thumbnailText"] == "CẦN 5 BÀN"
    assert props["coverData"]["matchup"] == "CAHN vs BẮC NINH"
    assert props["coverData"]["subhead"] == "BẪY ĐUA NGÔI ĐẦU"
    assert (ep_dir / "assets" / "cover_bg.png").is_file()
    assert (ep_dir / "assets" / "cover_final.png").is_file()

    s5 = packager.run_finishing_stage(ep_dir, prefer_nvenc=False)
    thumb_bytes = Path(s5["thumbnail_png"]).read_bytes()
    qa_3s_bytes = (ep_dir / "qa_frames" / "qa_01_hook_3s.png").read_bytes()
    assert hashlib.sha256(thumb_bytes).hexdigest() != hashlib.sha256(qa_3s_bytes).hexdigest()

    fb_path = Path(s5["facebook_post_txt"])
    assert fb_path.is_file()
    fb_text = fb_path.read_text(encoding="utf-8")
    assert "=== CAPTION REELS ===" in fb_text
    assert "=== BÌNH LUẬN GHIM ===" in fb_text
    assert "=== TỆP ĐĂNG TẢI ===" in fb_text
    assert "football_reels_vi" not in fb_text
    assert "#vleague" in fb_text
    assert "Anh em dự đoán CAHN thắng cách biệt mấy bàn tối nay?" in fb_text
