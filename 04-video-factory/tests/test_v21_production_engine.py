"""Comprehensive unit & integration tests for Cross-Channel Production Engine v2.1.

Covers:
1. Deterministic 7-gate `qa_validator.py` on BOTH `9:16` and `16:9` channels (PASS & FAIL cases).
2. Exact token-cursor scene sync (`compute_exact_scene_spans`, 0.00s drift).
3. Punctuation-first subtitle chunker (`chunk_words_punctuation_first`) protecting `2.75` and `4-0` with 0 merged sentences.
4. Internal ad/scene-cut detector (`detect_internal_cuts`) on synthetic hard-cut vs clean clips.
5. `sports_pulse` procedural BGM generator (`ensure_sports_pulse_bgm`).
6. `script_gate.py` v2.1 anti-news, banned `chấp`, and dangling Vietnamese ending rules.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
for p in (
    PROJECT_ROOT / "01-skills-and-governance" / "schemas",
    PROJECT_ROOT / "04-video-factory" / "01-script-and-loop",
    PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync",
    PROJECT_ROOT / "04-video-factory" / "03-asset-factory",
    PROJECT_ROOT / "04-video-factory" / "04-remotion-compositor",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import aligner  # noqa: E402
import asset_factory  # noqa: E402
import audio_processor  # noqa: E402
import qa_validator  # noqa: E402
import render_runner  # noqa: E402
import script_gate  # noqa: E402
import timeline_builder  # noqa: E402
from models import AlignmentDocument, ScriptDocument, WordTiming  # noqa: E402


def test_punctuation_first_subtitle_chunker_protects_decimals_scores_and_never_merges() -> None:
    text = (
        "Vượt rào 5 bàn là cái bẫy nặng. "
        "Tỷ lệ bàn thắng 2.75 và tỷ số 4-0 không hề dễ! "
        "Chốt cửa sáng hai đội cùng ghi bàn?"
    )
    tokens = aligner.tokenize_script_text(text)
    words = [
        WordTiming(word=tok, start=round(i * 0.25, 3), end=round((i + 1) * 0.25, 3))
        for i, tok in enumerate(tokens)
    ]

    beats = aligner.chunk_words_punctuation_first(words, min_words=4, max_words=6)
    assert len(beats) >= 3

    # Reconstructed tokens must match 100% verbatim
    beat_texts = [" ".join(w.word for w in b) for b in beats]
    reconstructed = " ".join(beat_texts).split()
    assert reconstructed == tokens

    # No beat may merge two sentences separated by . ? ! (while protecting 2.75 and 4-0)
    for t in beat_texts:
        assert qa_validator.SENTENCE_MERGE_RE.search(t.strip()) is None, f"Merged sentence detected: {t}"

    # Decimals & scores must stay intact inside a single beat
    all_text = "\n".join(beat_texts)
    assert "2.75" in all_text
    assert "4-0" in all_text


def test_exact_token_cursor_scene_sync_zero_drift() -> None:
    script = ScriptDocument.model_validate(
        {
            "episode_id": "ep_sync_01",
            "channel_id": "football_reels_vi",
            "title": "CAHN vs Bac Ninh Sync Test",
            "thumbnail_text": "SYNC OK",
            "aspect_ratio": "9:16",
            "language": "vi",
            "hook_formula_id": "the-question",
            "hook_score": 80.0,
            "spoken_keyword_in_first_10s": True,
            "loop_check_passed": True,
            "scenes": [
                {
                    "id": "s01",
                    "visual_mode": "action",
                    "text": "Đừng vội tin CAHN thắng dễ 4-0.",
                    "visual_cue": "footage:clip1.mp4",
                    "estimated_sec": 3.0,
                },
                {
                    "id": "s02",
                    "visual_mode": "center_data",
                    "text": "Bàn sân khách là 9 so với 12.",
                    "visual_cue": "footage:clip2.mp4",
                    "estimated_sec": 3.0,
                },
                {
                    "id": "s03",
                    "visual_mode": "center_data",
                    "is_verdict": True,
                    "text": "Chốt tỷ số CAHN thắng 3-1.",
                    "visual_cue": "footage:clip3.mp4",
                    "estimated_sec": 3.0,
                },
            ],
        }
    )

    all_tokens = aligner.tokenize_script_text(" ".join(s.text for s in script.scenes))
    words = [
        WordTiming(word=tok, start=round(0.10 + i * 0.30, 3), end=round(0.35 + i * 0.30, 3))
        for i, tok in enumerate(all_tokens)
    ]
    total_dur = round(words[-1].end + 0.35, 3)
    alignment = AlignmentDocument(duration_sec=total_dur, words=words)

    spans = timeline_builder.compute_exact_scene_spans(script, alignment)
    assert len(spans) == 3
    assert spans[0]["start_sec"] == 0.0
    assert spans[-1]["end_sec"] == total_dur

    # Verify exact cursor slicing matches first word of scene 2 & scene 3 with 0.000s drift
    n1 = len(aligner.tokenize_script_text(script.scenes[0].text))
    n2 = len(aligner.tokenize_script_text(script.scenes[1].text))
    assert spans[1]["start_sec"] == pytest.approx(words[n1].start, abs=1e-6)
    assert spans[2]["start_sec"] == pytest.approx(words[n1 + n2].start, abs=1e-6)


def test_detect_internal_cuts_catches_hard_ad_cut_and_passes_smooth_clip(tmp_path: Path) -> None:
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None

    # 1. Clean continuous clip (single smooth gradient) -> 0 cuts
    clean_mp4 = tmp_path / "clean.mp4"
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "color=c=#1E3A5F:s=360x640:r=24:d=3",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(clean_mp4),
        ],
        check=True,
        capture_output=True,
    )
    clean_res = asset_factory.detect_internal_cuts(clean_mp4, threshold=0.42)
    assert clean_res["ad_or_cut_detected"] is False

    # 2. Hard cut clip (blue -> bright red -> green banner flash at 1.5s) -> detects internal cut!
    cut_mp4 = tmp_path / "ad_cut.mp4"
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "color=c=#001144:s=360x640:r=24:d=1.5",
            "-f", "lavfi", "-i", "color=c=#FFDD00:s=360x640:r=24:d=1.5",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(cut_mp4),
        ],
        check=True,
        capture_output=True,
    )
    cut_res = asset_factory.detect_internal_cuts(cut_mp4, threshold=0.42)
    assert cut_res["ad_or_cut_detected"] is True
    assert len(cut_res["cut_timestamps"]) >= 1


def test_ensure_sports_pulse_bgm_creates_valid_stereo_wav(tmp_path: Path) -> None:
    wav_path = audio_processor.ensure_sports_pulse_bgm(project_root=tmp_path, duration_sec=4.0)
    assert wav_path.is_file()
    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getnchannels() == 2
        dur = wf.getnframes() / float(wf.getframerate())
        assert 3.9 <= dur <= 4.1


def test_script_gate_v21_blocks_news_recital_dangling_ending_and_chap(tmp_path: Path) -> None:
    base = {
        "episode_id": "ep_v21_lint",
        "channel_id": "football_reels_vi",
        "title": "CAHN vs Bac Ninh: Bay Cach Biet O Hang Day?",
        "thumbnail_text": "CAN THANG 5 BAN",
        "aspect_ratio": "9:16",
        "language": "vi",
        "hook_formula_id": "the-question",
        "hook_score": 83.0,
        "hook_en_gloss": "Before you assume CAHN easily beat Bac Ninh in V-League, why does winning 4-0 still lose them first place?",
        "spoken_keyword_in_first_10s": True,
        "loop_check_passed": True,
    }

    # 1. Kickoff time recital + dangling ending + "chấp" -> FAILED on all 3
    bad_script = tmp_path / "bad_news.json"
    bad_script.write_text(
        json.dumps(
            {
                **base,
                "scenes": [
                    {
                        "id": "s01",
                        "text": "Trận đấu lúc 19h15 ngày 25/12, CAHN chấp sâu trước Bắc Ninh.",
                        "visual_cue": "footage:a.mp4",
                        "estimated_sec": 3.5,
                    },
                    {
                        "id": "s02",
                        "text": "Nam Định 30 điểm, CAHN 27 điểm, Bắc Ninh 12 điểm nên rất căng thẳng khi",
                        "visual_cue": "footage:b.mp4",
                        "estimated_sec": 4.0,
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    rep = script_gate.evaluate_script(bad_script, min_hook_score=75.0)
    assert rep["status"] == "FAILED"
    reasons_text = "\n".join(rep["reasons"])
    assert "kickoff timestamp" in reasons_text
    assert "standings recital" in reasons_text
    assert "Dangling ending" in reasons_text
    assert any(m["word"] == "chấp" for m in rep["banned_words_check"]["matches"])


def test_qa_validator_passes_both_9_16_and_16_9_and_flags_violations(tmp_path: Path) -> None:
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None

    # Build a clean 1280x720 source video (10s) for both tests
    src_hd = tmp_path / "src_hd.mp4"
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

    # --- A. 9:16 football_reels_vi full 7/7 PASS ---
    ep_916 = tmp_path / "ep_916_ok"
    for sub in ("assets", "qa_frames", "output"):
        (ep_916 / sub).mkdir(parents=True)
    (ep_916 / "script.json").write_text(
        json.dumps(
            {
                "episode_id": "ep_916_ok",
                "channel_id": "football_reels_vi",
                "title": "CAHN vs Bắc Ninh: Bẫy Cách Biệt Ở Hàng Đẫy?",
                "thumbnail_text": "CẦN THẮNG 5 BÀN",
                "caption_body": "Thắng 4-0 vẫn xếp nhì, chốt CAHN thắng 3-1 tại Hàng Đẫy.",
                "pinned_comment": "Anh em dự đoán tỷ số nào?",
                "cover_data": {
                    "league": "V-LEAGUE",
                    "home_team": "CAHN",
                    "away_team": "BẮC NINH",
                    "source_video": str(src_hd),
                    "source_time_sec": 1.0,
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
                        "visual_mode": "action",
                        "text": "Đừng vội tin CAHN thắng dễ 4-0 trước Bắc Ninh.",
                        "visual_cue": f"footage:{src_hd}|start=0.5",
                        "on_screen_text": "BẪY CÁCH BIỆT",
                        "estimated_sec": 3.0,
                    },
                    {
                        "id": "s02",
                        "visual_mode": "center_data",
                        "is_verdict": True,
                        "text": "Chốt tỷ số CAHN thắng 3-1 tại Hàng Đẫy.",
                        "visual_cue": f"footage:{src_hd}|start=1.5",
                        "on_screen_text": "CHỐT 3-1",
                        "display_data": {"card_type": "score_verdict", "home_score": 3, "away_score": 1},
                        "estimated_sec": 3.0,
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    audio_processor.run_audio_sync_stage(ep_916, tts_mode="mock", whisper_engine="mock")
    asset_factory.run_asset_factory(ep_916, asset_mode="mock")
    render_runner.run_remotion_stage(ep_916, render_mode="ffmpeg-fallback")

    rep_916 = json.loads((ep_916 / "qa_report.json").read_text(encoding="utf-8"))
    assert rep_916["status"] == "PASSED", f"9:16 QA failed: {rep_916}"
    assert rep_916["passed_gates"] == 7
    sheet_path = qa_validator.generate_all_scenes_sheet(ep_916)
    assert sheet_path is not None and sheet_path.is_file()

    # Inject a forbidden policy word into facebook_post.txt -> check_clean_package MUST FAIL
    (ep_916 / "output" / "facebook_post.txt").write_text("Soi kèo nhà cái tối nay", encoding="utf-8")
    bad_pkg = qa_validator.check_clean_package(ep_916)
    assert bad_pkg["passed"] is False

    # --- B. 16:9 English channel full 7/7 PASS (verifies cross-channel compatibility) ---
    ep_169 = tmp_path / "ep_169_en"
    for sub in ("assets", "qa_frames", "output"):
        (ep_169 / sub).mkdir(parents=True)
    (ep_169 / "script.json").write_text(
        json.dumps(
            {
                "episode_id": "ep_169_en",
                "channel_id": "ch_template_001",
                "title": "Why 97% of Channels Stall Before Video 30",
                "thumbnail_text": "FIX RETENTION",
                "aspect_ratio": "16:9",
                "language": "en",
                "hook_formula_id": "the-statistic",
                "hook_score": 80.0,
                "spoken_keyword_in_first_10s": True,
                "loop_check_passed": True,
                "scenes": [
                    {
                        "id": "s01",
                        "visual_mode": "action",
                        "text": "Most creators spend ten hours editing while ignoring the first five seconds.",
                        "visual_cue": "Clean retention chart card",
                        "on_screen_text": "FIRST 5 SECONDS",
                        "estimated_sec": 3.5,
                    },
                    {
                        "id": "s02",
                        "visual_mode": "center_data",
                        "text": "Fix the opening promise first and watch average view duration climb.",
                        "visual_cue": "Metric comparison card",
                        "on_screen_text": "PROMISE FIRST",
                        "estimated_sec": 3.5,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    audio_processor.run_audio_sync_stage(ep_169, tts_mode="mock", whisper_engine="mock")
    asset_factory.run_asset_factory(ep_169, asset_mode="mock")
    render_runner.run_remotion_stage(ep_169, render_mode="ffmpeg-fallback")

    rep_169 = json.loads((ep_169 / "qa_report.json").read_text(encoding="utf-8"))
    assert rep_169["status"] == "PASSED", f"16:9 QA failed: {rep_169}"
    assert rep_169["passed_gates"] == 7
    assert rep_169["gates"]["check_layout_ergonomics"]["aspect_ratio"] == "16:9"


def test_vietnamese_compound_word_and_proper_noun_subtitle_lock() -> None:
    """v2.2: Never split consecutive proper nouns or fixed 2-syllable Vietnamese compounds across subtitle beats."""
    narration = (
        "Đừng vội tin CAHN gặp tân binh Bắc Ninh ở Hàng Đẫy là chắc ngôi đầu. "
        "Đá bù vòng 8 V-League giấu cái bẫy cực nặng cho người tin cửa trên thắng đậm. "
        "Thắng trắng 4-0 vẫn xếp nhì, vì thua bàn thắng sân khách 9 so với 12. "
        "Để vô địch lượt đi, thầy trò Polking buộc thắng cách biệt 5 bàn. "
        "Áp lực dâng cao sớm ép Quang Hải và Leo Artur bỏ lại khoảng trống sau lưng. "
        "Bắc Ninh mới âm 3 bàn sau 12 vòng, dàn cựu binh Hải Huy, Văn Công và Brenner đá cực lì. "
        "Vượt rào 5 bàn là cái bẫy nặng. Cửa sáng nhất là thế trận cởi mở, hai đội cùng nổ súng. "
        "Chốt tỷ số CAHN thắng 3-1, đủ 3 điểm nhưng hụt cách biệt, đành nhìn Nam Định lên ngôi."
    )
    tokens = aligner.tokenize_script_text(narration)
    words = [
        WordTiming(word=tok, start=round(i * 0.22, 3), end=round((i + 1) * 0.22, 3))
        for i, tok in enumerate(tokens)
    ]
    beats = aligner.chunk_words_punctuation_first(words, min_words=4, max_words=6)
    beat_texts = [" ".join(w.word for w in b) for b in beats]

    # Exact verbatim preservation
    assert " ".join(beat_texts).split() == tokens

    # Verify ZERO locked boundaries are broken between adjacent beats
    for idx in range(len(beats) - 1):
        left_last = beats[idx][-1].word
        right_first = beats[idx + 1][0].word
        assert not aligner.is_locked_vi_pair(left_last, right_first), (
            f"Broken Vietnamese compound/proper-noun pair across beats: '{left_last}' | '{right_first}' "
            f"in '{beat_texts[idx]}' / '{beat_texts[idx + 1]}'"
        )

    # Specifically confirm key phrases stay intact inside single beats
    joined_lines = "\n".join(beat_texts)
    for phrase in (
        "tân binh",
        "Bắc Ninh",
        "Hàng Đẫy",
        "ngôi đầu",
        "cửa trên",
        "sân khách",
        "lượt đi",
        "cách biệt",
        "Quang Hải",
        "Leo Artur",
        "cựu binh",
        "Hải Huy",
        "Văn Công",
        "thế trận",
        "hai đội",
        "nổ súng",
        "tỷ số",
        "Nam Định",
    ):
        assert phrase in joined_lines, f"Expected intact phrase '{phrase}' in subtitle beats:\n{joined_lines}"


def test_verdict_sub_thud_and_clean_metadata_description_no_bullets(tmp_path: Path) -> None:
    """v2.2: Verify 0.35s 58Hz verdict_sub_thud.wav and clean metadata.json description (no legacy bullets)."""
    # 1. Verdict sub-thud WAV check
    thud_wav = audio_processor.ensure_verdict_sub_thud(project_root=tmp_path)
    assert thud_wav.is_file()
    with wave.open(str(thud_wav), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getnchannels() == 2
        dur = wf.getnframes() / float(wf.getframerate())
        assert 0.33 <= dur <= 0.37

    # 2. Clean metadata.json description using caption_body directly (no legacy 4-bullet dump)
    PACKAGER_DIR = PROJECT_ROOT / "04-video-factory" / "05-finishing-packaging"
    if str(PACKAGER_DIR) not in sys.path:
        sys.path.insert(0, str(PACKAGER_DIR))
    import packager  # noqa: E402

    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None

    ep_dir = tmp_path / "ep_clean_meta"
    for sub in ("assets", "qa_frames", "output"):
        (ep_dir / sub).mkdir(parents=True)

    src_hd = tmp_path / "src_hd2.mp4"
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=8",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(src_hd),
        ],
        check=True,
        capture_output=True,
    )

    caption_body = (
        "Thắng 4-0 vẫn xếp dưới Nam Định vì kém bàn sân khách (9 vs 12).\n"
        "Chốt kịch bản CAHN thắng 3-1 tại Hàng Đẫy."
    )
    (ep_dir / "script.json").write_text(
        json.dumps(
            {
                "episode_id": "ep_clean_meta",
                "channel_id": "football_reels_vi",
                "title": "CAHN vs Bắc Ninh: Bẫy Cách Biệt Ở Hàng Đẫy?",
                "thumbnail_text": "CẦN THẮNG 5 BÀN",
                "caption_body": caption_body,
                "pinned_comment": "Anh em đoán mấy bàn?",
                "cover_data": {
                    "league": "V-LEAGUE",
                    "home_team": "CAHN",
                    "away_team": "BẮC NINH",
                    "source_video": str(src_hd),
                    "source_time_sec": 1.0,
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
                        "visual_mode": "action",
                        "shot_mood": "intense_attack",
                        "text": "Đừng vội tin CAHN thắng dễ 4-0 trước Bắc Ninh.",
                        "visual_cue": f"footage:{src_hd}|start=0.5",
                        "on_screen_text": "BẪY NGÔI ĐẦU",
                        "estimated_sec": 3.0,
                    },
                    {
                        "id": "s02",
                        "visual_mode": "center_data",
                        "shot_mood": "verdict",
                        "is_verdict": True,
                        "text": "Chốt tỷ số CAHN thắng 3-1 tại Hàng Đẫy.",
                        "visual_cue": f"footage:{src_hd}|start=1.2",
                        "on_screen_text": "CHỐT 3-1",
                        "display_data": {"card_type": "score_verdict", "home_score": 3, "away_score": 1},
                        "estimated_sec": 3.0,
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    s2 = audio_processor.run_audio_sync_stage(ep_dir, tts_mode="mock", whisper_engine="mock")
    assert s2["verdict_thud_sec"] is not None and s2["verdict_thud_sec"] > 0.0
    asset_factory.run_asset_factory(ep_dir, asset_mode="mock")
    render_runner.run_remotion_stage(ep_dir, render_mode="ffmpeg-fallback")
    s5 = packager.run_finishing_stage(ep_dir, prefer_nvenc=False)

    meta = json.loads(Path(s5["metadata_json"]).read_text(encoding="utf-8"))
    assert caption_body in meta["description"]
    assert "#vleague" in meta["description"]
    assert "Điểm nhấn chiến thuật" not in meta["description"]
    assert "\n- BẪY NGÔI ĐẦU" not in meta["description"]
    assert "football_reels_vi" not in meta["description"]

