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

    # Verify 48kHz stereo output and leading-only trim + 0.35s tail pad (never cuts final syllable)
    with wave.open(str(raw_wav), "rb") as wf_raw, wave.open(str(clean_wav), "rb") as wf_clean:
        raw_dur = wf_raw.getnframes() / float(wf_raw.getframerate())
        clean_dur = wf_clean.getnframes() / float(wf_clean.getframerate())
        assert wf_clean.getframerate() == 48000
        assert wf_clean.getnchannels() == 2
        assert clean_dur > 0.5 and raw_dur > 0.5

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


def test_map_whisper_timings_to_script_preserves_exact_vietnamese_and_monotonic() -> None:
    from models import WordTiming

    script_text = "Trước khi CAHN thắng 4-0 tại V-League, Bắc Ninh xếp hạng 11."
    whisper_words = [
        WordTiming(word="Trước", start=0.0, end=0.25),
        WordTiming(word="khi", start=0.25, end=0.45),
        WordTiming(word="CA", start=0.45, end=0.70),
        WordTiming(word="Hardner", start=0.70, end=1.10),
        WordTiming(word="tháng", start=1.10, end=1.35),
        WordTiming(word="4", start=1.35, end=1.55),
        WordTiming(word="không", start=1.55, end=1.80),
        WordTiming(word="tại", start=1.80, end=2.05),
        WordTiming(word="Vê", start=2.05, end=2.30),
        WordTiming(word="Lích", start=2.30, end=2.60),
        WordTiming(word="Bắc", start=2.65, end=2.90),
        WordTiming(word="Ninh", start=2.90, end=3.15),
        WordTiming(word="xếp", start=3.15, end=3.40),
        WordTiming(word="hạng", start=3.40, end=3.65),
        WordTiming(word="11", start=3.65, end=4.00),
    ]

    mapped = aligner.map_whisper_timings_to_script(whisper_words, script_text, total_duration=4.0)
    assert [w.word for w in mapped] == script_text.split()
    for idx, w in enumerate(mapped):
        assert w.end > w.start
        if idx > 0:
            assert w.start >= mapped[idx - 1].end
    # Exact anchor verification
    cahn = next(w for w in mapped if w.word == "CAHN")
    assert 0.44 <= cahn.start <= 0.50
    score = next(w for w in mapped if w.word == "4-0")
    assert score.end <= 1.81


def test_normalize_text_for_tts_football_pronunciation_and_regex_rules() -> None:
    pron_map = tts_adapter.load_pronunciation_map("football_reels_vi")
    raw = (
        "19h15 ngày 25/12 ở SVĐ Hàng Đẫy, đá bù vòng 8 LPBank V-League: "
        "CAHN của HLV Polking (+12) thắng 4-0 hay 5-1 trước Bắc Ninh (hiệu số -3), "
        "với Leo Artur, Brenner và Raphael Santos. Dự đoán 3-1."
    )
    spoken = tts_adapter.normalize_text_for_tts(raw, pron_map)
    assert "mười chín giờ mười lăm" in spoken
    assert "25 tháng 12" in spoken
    assert "sân vận động Hàng Đẫy" in spoken
    assert "Lờ Pê Banh Vê Lích" in spoken
    assert "Công An Hà Nội" in spoken
    assert "huấn luyện viên Pôn-king" in spoken
    assert "dương 12" in spoken
    assert "bốn không" in spoken
    assert "năm một" in spoken
    assert "hiệu số âm 3" in spoken
    assert "Lê-ô Ác-tua" in spoken
    assert "Bơ-ren-nơ" in spoken
    assert "Ra-pha-en San-tốt" in spoken
    assert "ba một" in spoken


def test_audio_processor_applies_035s_tail_pad_for_9_16(tmp_path: Path) -> None:
    """Verify 9:16 audio processing keeps leading-only silence trim + apad=pad_dur=0.35 tail."""
    raw_wav = tts_adapter.synthesize_mock_wav("Một câu nói ngắn để kiểm tra đuôi âm thanh", tmp_path / "raw.wav")
    clean_916 = tmp_path / "clean_916.wav"

    # Build a raw WAV with ZERO leading/trailing silence so leading-only trim removes ~0s and apad adds +0.35s
    import struct

    sr = 48000
    n_samples = sr  # exactly 1.000s voiced tone
    buf = bytearray()
    for i in range(n_samples):
        val = int(12000 * __import__("math").sin(2.0 * 3.14159265 * 220.0 * (i / sr)))
        buf.extend(struct.pack("<hh", val, val))
    zero_pad_wav = tmp_path / "voiced_1s.wav"
    with wave.open(str(zero_pad_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))

    metrics = audio_processor.process_voice_audio(zero_pad_wav, clean_916, aspect_ratio="9:16")
    assert clean_916.is_file()
    assert raw_wav.is_file()
    # 1.00s voiced input + 0.35s apad tail -> ~1.35s output
    assert 1.28 <= metrics.duration_sec <= 1.44
