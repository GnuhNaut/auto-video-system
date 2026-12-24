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
