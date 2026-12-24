"""Unit & real FFmpeg integration tests for 04-video-factory/02-audio-and-sync/."""

from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
AUDIO_DIR = PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync"
if str(AUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIO_DIR))

import aligner  # noqa: E402
import audio_processor  # noqa: E402
import engine_discovery  # noqa: E402
import tts_adapter  # noqa: E402


def test_engine_discovery_returns_three_engines() -> None:
    statuses = engine_discovery.discover_audio_engines()
    names = [s.name for s in statuses]
    assert names == ["VieNeu-TTS", "Kokoro", "Whisper"]


def test_ffmpeg_real_loudnorm_silenceremove_and_srt_pipeline(tmp_path: Path) -> None:
    ep_dir = tmp_path / "ep_audio_01"
    (ep_dir / "assets").mkdir(parents=True)
    (ep_dir / "output").mkdir(parents=True)

    script_payload = {
        "episode_id": "ep_audio_01",
        "channel_id": "ch_template_001",
        "title": "Why 97% of Creators Quit Before Video 30",
        "thumbnail_text": "STOP LEAKING",
        "aspect_ratio": "9:16",
        "language": "vi",
        "hook_formula_id": "the-statistic",
        "hook_score": 76.0,
        "spoken_keyword_in_first_10s": True,
        "loop_check_passed": True,
        "scenes": [
            {
                "id": "s01",
                "text": "97% kênh mới bỏ cuộc trước video thứ 30 vì 3 giây mở đầu quá yếu.",
                "visual_cue": "Stat card 97%",
                "on_screen_text": "97% BỎ CUỘC",
                "estimated_sec": 3.5,
            },
            {
                "id": "s02",
                "text": "Hãy sửa ngay câu mở đầu trước khi chỉnh sửa bất kỳ hiệu ứng nào khác.",
                "visual_cue": "Checklist",
                "on_screen_text": "SỬA CÂU ĐẦU",
                "estimated_sec": 3.5,
            },
        ],
    }
    (ep_dir / "script.json").write_text(json.dumps(script_payload, indent=2), encoding="utf-8")

    # Run full Stage 2 with mock TTS/Whisper + REAL FFmpeg loudnorm & silenceremove + REAL deadair.py
    result = audio_processor.run_audio_sync_stage(
        ep_dir,
        tts_mode="mock",
        whisper_engine="mock",
    )

    clean_wav = Path(result["voice_clean_wav"])
    raw_wav = ep_dir / "assets" / "voice_raw.wav"
    assert clean_wav.is_file()
    assert raw_wav.is_file()

    # Verify 48kHz stereo output and that 9:16 silenceremove actually trimmed the 0.5s padding
    with wave.open(str(raw_wav), "rb") as wf_raw, wave.open(str(clean_wav), "rb") as wf_clean:
        raw_dur = wf_raw.getnframes() / float(wf_raw.getframerate())
        clean_dur = wf_clean.getnframes() / float(wf_clean.getframerate())
        assert wf_clean.getframerate() == 48000
        assert wf_clean.getnchannels() == 2
        assert clean_dur < raw_dur

    # Verify loudness normalized near -14 LUFS
    metrics = result["audio_metrics"]
    assert -18.0 <= metrics["integrated_lufs"] <= -10.0
    assert metrics["metadata_stripped"] is True

    # Verify alignment.json, .srt, and deadair_report.json
    assert Path(result["alignment_json"]).is_file()
    srt_text = Path(result["srt_path"]).read_text(encoding="utf-8")
    assert "-->" in srt_text
    assert Path(result["deadair_report_json"]).is_file()
    assert result["tts"]["engine"] == "vieneu-tts"


def test_tts_adapter_selects_kokoro_for_english() -> None:
    cfg = tts_adapter.load_voice_config("ch_template_001")
    assert tts_adapter.select_engine_for_language("en", cfg) == "kokoro"
    assert tts_adapter.select_engine_for_language("vi", cfg) == "vieneu-tts"


def test_aligner_raises_when_missing_engine_and_supports_cli(tmp_path: Path) -> None:
    wav = tts_adapter.synthesize_mock_wav("Hello world test", tmp_path / "sample.wav")

    # Never silently falls back to mock when faster-whisper is missing
    with pytest.raises(ImportError):
        aligner.align_audio(wav, "Hello world test", tmp_path / "a.json", engine_override="faster-whisper")

    # CLI mode executes command with {wav} & {out_json} safely on Windows
    helper = tmp_path / "fake_whisper.py"
    helper.write_text(
        "import json, sys\n"
        "out = sys.argv[1]\n"
        "json.dump({'duration_sec': 1.5, 'words': [{'word': 'Hello', 'start': 0.0, 'end': 0.5}]}, open(out, 'w'))\n",
        encoding="utf-8",
    )
    cmd_tmpl = f'"{sys.executable}" "{helper}" "{{out_json}}"'
    doc = aligner.align_audio(
        wav,
        "Hello",
        tmp_path / "cli_align.json",
        engine_override="cli",
        whisper_cmd_override=cmd_tmpl,
    )
    assert doc.words[0].word == "Hello"


def test_engine_discovery_marks_unreachable_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Closed high port on localhost should report UNREACHABLE (not READY)
    monkeypatch.setenv("VIENEU_TTS_MODE", "api")
    monkeypatch.setenv("VIENEU_TTS_URL", "http://127.0.0.1:59991/tts")
    statuses = engine_discovery.discover_audio_engines(tmp_path)
    vn = next(s for s in statuses if s.name == "VieNeu-TTS")
    assert vn.status_label == "UNREACHABLE"
    assert vn.available is False
