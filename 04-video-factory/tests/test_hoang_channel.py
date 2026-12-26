"""Automated tests for channel `hoang` (Hoang — 4-Lines 1v1, Trúc Ly voice, FB Reels 9:16)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT_GATE_DIR = PROJECT_ROOT / "04-video-factory" / "01-script-and-loop"
AUDIO_DIR = PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync"
COMP_DIR = PROJECT_ROOT / "04-video-factory" / "04-remotion-compositor"
PACK_DIR = PROJECT_ROOT / "04-video-factory" / "05-finishing-packaging"
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"

for p in (str(SCRIPT_GATE_DIR), str(AUDIO_DIR), str(COMP_DIR), str(PACK_DIR), str(SCHEMAS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from models import ScriptDocument, TimelineDocument, TimelineSceneTrack, TimelineSubtitleTrack  # noqa: E402
from packager import _build_facebook_post_text, load_seo_template  # noqa: E402
from qa_validator import check_clean_package, check_layout_ergonomics  # noqa: E402
from script_gate import evaluate_script  # noqa: E402
from tts_adapter import load_pronunciation_map, normalize_text_for_tts  # noqa: E402
from vieneu_cli_bridge import resolve_voice_target  # noqa: E402


def _load_hoang_validator():
    v_path = (
        PROJECT_ROOT
        / ".agents"
        / "skills"
        / "hoang-4lines-director"
        / "scripts"
        / "validate_hoang_script.py"
    )
    spec = importlib.util.spec_from_file_location("validate_hoang_script_test", str(v_path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sample_hoang_script() -> dict:
    return {
        "episode_id": "ep_hoang_chelsea_villa_test",
        "channel_id": "hoang",
        "title": "Chelsea vs Aston Villa: 4 tuyen ai hon ai?",
        "thumbnail_text": "BAY 3 BAN",
        "caption_body": (
            "Chelsea gặp Aston Villa tại Premier League với thế trận đôi công cực căng.\n"
            "Hoang chấm thẳng 4 tuyến 1v1 để xem đội nào thực sự nhỉnh hơn."
        ),
        "pinned_comment": "Anh em thấy Hoang chấm tuyến giữa thế đã chuẩn chưa? Dự đoán tỷ số bên dưới nhé!",
        "cover_data": {
            "league": "PREMIER LEAGUE",
            "home_team": "Chelsea",
            "away_team": "Aston Villa",
            "home_badge": "chelsea",
            "away_badge": "aston_villa",
            "home_color": "#0EA5E9",
            "away_color": "#F59E0B",
            "headline_top": "CỬA SÁNG",
            "headline_accent": "3 BÀN+",
            "subhead": "SO KÈ 4 TUYẾN 1V1",
        },
        "aspect_ratio": "9:16",
        "language": "vi",
        "hook_formula_id": "the-warning",
        "hook_score": 82.0,
        "hook_en_gloss": (
            "Before you back Chelsea in Premier League, why could 27 goals conceded cost them 2 of 4 lines against Aston Villa?"
        ),
        "spoken_keyword_in_first_10s": True,
        "loop_check_passed": True,
        "scenes": [
            {
                "id": "s01",
                "text": "Trước khi anh em tin Chelsea ăn gọn Aston Villa tại Premier League, hãy nhìn 27 bàn thua khiến họ dễ trả giá ở 4 tuyến.",
                "visual_cue": "Close-up Cole Palmer warming up at Stamford Bridge",
                "visual_mode": "center_data",
                "display_data": {
                    "card_type": "hoang_hook",
                    "kicker": "PREMIER LEAGUE · SO 4 TUYẾN",
                    "headline": "CHELSEA VS ASTON VILLA",
                    "subline": "27 BÀN THUA · AI ĂN 4 TUYẾN?",
                },
                "estimated_sec": 4.2,
            },
            {
                "id": "s02",
                "text": "Hai đội đứng sát nhau nên từng pha đối đầu trực diện đều định đoạt cục diện.",
                "visual_cue": "High-tempo midfield duel footage",
                "visual_mode": "action",
                "display_data": {"card_type": "raw_action"},
                "estimated_sec": 3.5,
            },
            {
                "id": "s03",
                "text": "Trong khung gỗ, thủ môn đội khách đang giữ bốn trận sạch lưới, ổn định hơn hẳn chủ nhà nên cộng một cho Villa.",
                "visual_cue": "Goalkeeper diving save close-up",
                "visual_mode": "center_data",
                "display_data": {
                    "card_type": "hoang_duel",
                    "line_key": "gk",
                    "line_label": "THỦ MÔN",
                    "winner": "away",
                    "stat_callout": "GIỮ SẠCH LƯỚI: CHELSEA 2 · VILLA 4",
                    "home_player": "Sánchez",
                    "away_player": "Martínez",
                    "home_role": "Thiếu ổn định",
                    "away_role": "4 trận sạch lưới",
                    "note": "Khung gỗ đội khách chắc tay hơn",
                },
                "estimated_sec": 4.8,
            },
            {
                "id": "s04",
                "text": "Lên hàng thủ, Chelsea thủng 27 bàn lại hụt cánh phải, bộ tứ đội khách giữ cự ly kín hơn nên Villa ăn thêm tuyến này.",
                "visual_cue": "Defensive line organizing offside trap",
                "visual_mode": "center_data",
                "display_data": {
                    "card_type": "hoang_duel",
                    "line_key": "def",
                    "line_label": "HÀNG THỦ",
                    "winner": "away",
                    "stat_callout": "BÀN THUA MÙA NÀY: CHELSEA 27",
                    "home_player": "Colwill",
                    "away_player": "Pau Torres",
                    "home_role": "Hở biên phải",
                    "away_role": "Giữ cự ly kín",
                    "note": "Hàng thủ Villa kỷ luật hơn",
                },
                "estimated_sec": 4.8,
            },
            {
                "id": "s05",
                "text": "Nhưng cục diện lập tức xoay chiều khi bóng đẩy lên giữa sân.",
                "visual_cue": "Midfielder driving forward with the ball",
                "visual_mode": "action",
                "display_data": {"card_type": "raw_action"},
                "estimated_sec": 3.0,
            },
            {
                "id": "s06",
                "text": "Khu trung tuyến, Caicedo và Enzo áp đảo nhịp thu hồi lẫn chuyền xuyên tuyến, điểm này thuộc về Chelsea.",
                "visual_cue": "Midfield tackle and line-breaking pass",
                "visual_mode": "center_data",
                "display_data": {
                    "card_type": "hoang_duel",
                    "line_key": "mid",
                    "line_label": "TUYẾN GIỮA",
                    "winner": "home",
                    "stat_callout": "KIỂM SOÁT NHỊP: CAICEDO · ENZO",
                    "home_player": "Caicedo",
                    "away_player": "Kamara",
                    "home_role": "Thu hồi & kéo bóng",
                    "away_role": "Chịu áp lực lớn",
                    "note": "Chelsea làm chủ khu trung tuyến",
                },
                "estimated_sec": 4.6,
            },
            {
                "id": "s07",
                "text": "Và trên hàng công, Palmer bén trên sân nhà nhưng Watkins phản công cũng cực sắc, tuyến này chấm hòa.",
                "visual_cue": "Forward strike on goal celebration",
                "visual_mode": "center_data",
                "display_data": {
                    "card_type": "hoang_duel",
                    "line_key": "fwd",
                    "line_label": "HÀNG CÔNG",
                    "winner": "draw",
                    "stat_callout": "HỎA LỰC ĐÔI CÔNG ĐỒNG ĐỀU",
                    "home_player": "Cole Palmer",
                    "away_player": "Watkins",
                    "home_role": "Sắc bén sân nhà",
                    "away_role": "Phản công tốc độ",
                    "note": "Hai mũi nhọn ngang tài ngang sức",
                },
                "estimated_sec": 4.6,
            },
            {
                "id": "s08",
                "text": "Tổng bốn tuyến đội khách nhỉnh nhẹ, hai bên đều công bén thủ hở nên thế trận cởi mở dễ vượt mốc 3 bàn, chốt hòa 2-2. Anh em thấy tuyến giữa chấm thế chuẩn chưa? Nhấn theo dõi Hoang để xem chấm 4 tuyến vòng sau.",
                "visual_cue": "Stadium crowd tense final whistle shot",
                "visual_mode": "center_data",
                "is_verdict": True,
                "display_data": {
                    "card_type": "hoang_verdict",
                    "line_summary": "TỔNG 4 TUYẾN: CHELSEA 1 - 2 VILLA",
                    "predicted_score": "2 - 2",
                    "pick_angle": "HAI ĐỘI NỔ SÚNG · VƯỢT MỐC 3 BÀN",
                    "question_cta": "Tuyến giữa chấm thế chuẩn chưa? Theo dõi Hoang nhé!",
                },
                "estimated_sec": 6.5,
            },
        ],
    }


def test_truc_ly_voice_preset_resolution() -> None:
    assert resolve_voice_target("truc_ly") == ("preset", "Trúc Ly")
    assert resolve_voice_target("Trúc Ly") == ("preset", "Trúc Ly")
    assert resolve_voice_target("trúc ly") == ("preset", "Trúc Ly")
    assert resolve_voice_target("preset:Trúc Ly") == ("preset", "Trúc Ly")


def test_hoang_channel_config_integrity() -> None:
    ch_dir = PROJECT_ROOT / "01-skills-and-governance" / "channels" / "hoang"
    for fname in (
        "channel.json",
        "brand-dna.json",
        "voice-config.json",
        "audio-profile.json",
        "seo-template.json",
        "pronunciation-map.json",
        "dossier-template.json",
        "voice.md",
        "DESIGN_DOSSIER.md",
    ):
        assert (ch_dir / fname).is_file(), f"Missing {fname} in channels/hoang/"

    ch_cfg = json.loads((ch_dir / "channel.json").read_text(encoding="utf-8"))
    voice_cfg = json.loads((ch_dir / "voice-config.json").read_text(encoding="utf-8"))
    brand_dna = json.loads((ch_dir / "brand-dna.json").read_text(encoding="utf-8"))

    assert ch_cfg["channel_display_name"] == "Hoang"
    assert ch_cfg["cover_composition_id"] == "HoangCover"
    assert ch_cfg["forbid_betting_led_ads"] is True
    assert voice_cfg["voice_id"] == "truc_ly"
    assert voice_cfg["voice_preset"] == "Trúc Ly"
    assert brand_dna["aspect_ratio"] == "9:16"
    assert brand_dna["composition_contract"]["cover"] == "HoangCover"


def test_hoang_pronunciation_normalization_clean() -> None:
    pmap = load_pronunciation_map("hoang", project_root=PROJECT_ROOT)
    spoken = normalize_text_for_tts("Chelsea gặp Aston Villa tại Premier League, chốt hòa 2-2.", pmap)
    assert "Chen xi" in spoken
    assert "Át xtân Vi la" in spoken
    assert "Prê mi ơ Lích" in spoken
    assert "hai hai" in spoken


def test_hoang_script_gate_passes_valid_episode(tmp_path: Path) -> None:
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(_sample_hoang_script(), ensure_ascii=False, indent=2), encoding="utf-8")

    report = evaluate_script(script_path, min_hook_score=75.0, project_root=PROJECT_ROOT)
    assert report["status"] == "PASSED", f"Unexpected failures: {report['reasons']}"
    assert report["banned_words_check"]["passed"] is True
    assert report["hard_limits_and_choreography"]["passed"] is True


@pytest.mark.parametrize(
    "mutator,expected_substr",
    [
        (lambda d: d["scenes"][-1].update({"text": "Chốt kèo tài xỉu nổ lớn trận này."}), "Policy banned_words"),
        (lambda d: d["scenes"][0].update({"text": "Chen-xi đối đầu Át-tơn Vi-la hôm nay."}), "Policy banned_words"),
        (lambda d: d.update({"thumbnail_text": "BON CHU QUA DAI ROI"}), "title.py [thumb-length]"),
        (lambda d: d["scenes"].pop(2), "Missing required 4-line duel scene(s): gk"),
    ],
)
def test_hoang_script_gate_blocks_violations(tmp_path: Path, mutator, expected_substr: str) -> None:
    data = _sample_hoang_script()
    mutator(data)
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    report = evaluate_script(script_path, min_hook_score=75.0, project_root=PROJECT_ROOT)
    assert report["status"] == "FAILED"
    assert any(expected_substr in r for r in report["reasons"]), f"Expected {expected_substr!r} in {report['reasons']}"


def test_hoang_qa_ergonomics_and_clean_package_no_false_positive(tmp_path: Path) -> None:
    data = _sample_hoang_script()
    # Include a normal Vietnamese word containing "hoang" to ensure zero false-positive channel_id leak
    data["scenes"][1]["text"] = "Hàng thủ đội khách không hề hoang mang trước áp lực sân khách."
    (tmp_path / "script.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    tl = TimelineDocument(
        fps=30,
        width=1080,
        height=1920,
        total_frames=900,
        audio_path=str(tmp_path / "assets" / "voice_clean.wav"),
        scenes=[
            TimelineSceneTrack(scene_id=sc["id"], start_frame=i * 100, duration_frames=100, asset_path="clip.mp4")
            for i, sc in enumerate(data["scenes"])
        ],
        subtitles=[TimelineSubtitleTrack(text="Hoang chấm 4 tuyến chuẩn chỉnh", start_frame=0, end_frame=90)],
    )
    (tmp_path / "timeline.json").write_text(tl.model_dump_json(), encoding="utf-8")
    (tmp_path / "remotion_props.json").write_text(
        json.dumps({"timeline": json.loads(tl.model_dump_json()), "sceneCards": {}, "coverData": data["cover_data"]}),
        encoding="utf-8",
    )

    ergo = check_layout_ergonomics(tmp_path)
    assert ergo["passed"] is True
    assert ergo["center_data_band_pct"] == [24.0, 56.0]

    clean = check_clean_package(tmp_path, project_root=PROJECT_ROOT)
    assert clean["passed"] is True, f"Unexpected clean_package issues: {clean['issues']}"


def test_hoang_facebook_post_raw_seo_pack() -> None:
    script = ScriptDocument.model_validate(_sample_hoang_script())
    seo_tpl = load_seo_template("hoang", project_root=PROJECT_ROOT)
    post = _build_facebook_post_text(
        script,
        seo_tpl,
        pinned_comment=script.pinned_comment,
        mp4_name="chelsea-vs-aston-villa.mp4",
        png_name="chelsea-vs-aston-villa.png",
    )
    assert "=== CAPTION REELS ===" in post
    assert "=== BÌNH LUẬN GHIM ===" in post
    assert "#PremierLeague" in post
    assert "#Chelsea" in post
    assert "#AstonVilla" in post
    assert "#HoangBongDa" in post
    assert "Hoàng" not in post
    assert "kèo" not in post.lower()


def test_validate_hoang_script_cli_module() -> None:
    mod = _load_hoang_validator()
    res = mod.validate_hoang_script(_sample_hoang_script())
    assert res["status"] == "PASSED"
    assert res["lines_found"] == ["gk", "def", "mid", "fwd"]
    assert res["line_score"] == {"home": 1, "away": 2}
