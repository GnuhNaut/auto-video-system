"""Unit tests for 05-channel-ops-and-feedback (Retention Audit & Channel Initializer)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
for rel in (
    "05-channel-ops-and-feedback/retention-feedback",
    "05-channel-ops-and-feedback/launch-kits",
):
    p = str(PROJECT_ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

import init_channel  # noqa: E402
import run_retention_audit  # noqa: E402


def test_run_retention_audit_generates_diagnostic_report(tmp_path: Path) -> None:
    # Realistic retention CSV with a 35% hook leak and a steep cliff at 40%
    csv_file = tmp_path / "retention.csv"
    csv_file.write_text(
        "Elapsed video time (%),Audience retention (%)\n"
        "0,100\n"
        "5,78\n"
        "10,65\n"
        "20,62\n"
        "30,60\n"
        "40,42\n"
        "50,40\n"
        "60,38\n"
        "70,35\n"
        "80,32\n"
        "90,30\n"
        "100,28\n",
        encoding="utf-8",
    )
    srt_file = tmp_path / "ep.srt"
    srt_file.write_text(
        "1\n00:00:00,000 --> 00:00:10,000\nOpening hook line.\n\n"
        "2\n00:00:35,000 --> 00:00:45,000\nLong sponsor tangent nobody asked for.\n",
        encoding="utf-8",
    )
    audit_file = tmp_path / "audit_log.json"
    audit_file.write_text(
        json.dumps(
            {
                "episode_id": "ep_ret_01",
                "source_outlier_id": "vid_001",
                "hook_formula_id": "the-statistic",
                "hook_score": 52.0,
                "title_thumb_lint_passed": False,
                "loop_check_passed": True,
                "visual_qa_flags": ["missing_qa_frames"],
                "audio_metrics": {
                    "integrated_lufs": -14.0,
                    "true_peak_dbtp": -1.0,
                    "duration_sec": 100.0,
                    "metadata_stripped": True,
                },
            }
        ),
        encoding="utf-8",
    )

    report_path = run_retention_audit.generate_retention_audit(
        csv_file,
        srt_path=srt_file,
        audit_log_path=audit_file,
        out_dir=tmp_path / "reports",
    )
    assert report_path.is_file()
    content = report_path.read_text(encoding="utf-8")
    assert "ep_ret_01" in content
    assert "Hook Leak" in content
    assert "Cliff" in content
    assert "02-strategist.md" in content
    assert "03-art-director.md" in content


def test_init_channel_new_and_existing(tmp_path: Path) -> None:
    # Copy real _template into isolated tmp_path project
    src_tpl = PROJECT_ROOT / "01-skills-and-governance" / "channels" / "_template"
    dst_tpl = tmp_path / "01-skills-and-governance" / "channels" / "_template"
    shutil.copytree(src_tpl, dst_tpl)

    # 1. Brand new Vietnamese 9:16 channel
    res_new = init_channel.init_channel(
        "ch_vi_shorts_01",
        language="vi",
        aspect_ratio="9:16",
        existing=False,
        project_root=tmp_path,
    )
    brand_new = json.loads((res_new["channel_dir"] / "brand-dna.json").read_text(encoding="utf-8"))
    voice_new = json.loads((res_new["channel_dir"] / "voice-config.json").read_text(encoding="utf-8"))
    assert brand_new["channel_id"] == "ch_vi_shorts_01"
    assert brand_new["aspect_ratio"] == "9:16"
    assert voice_new["active_engine"] == "vieneu-tts"
    assert (res_new["channel_dir"] / "voice.md").is_file()
    assert "Ngâm nuôi kênh" in res_new["checklist"].read_text(encoding="utf-8")

    # 2. Existing English 16:9 channel
    res_ex = init_channel.init_channel(
        "ch_en_long_01",
        language="en",
        aspect_ratio="16:9",
        existing=True,
        project_root=tmp_path,
    )
    voice_ex = json.loads((res_ex["channel_dir"] / "voice-config.json").read_text(encoding="utf-8"))
    assert voice_ex["active_engine"] == "kokoro"
    assert "Khám bệnh Audience Retention" in res_ex["checklist"].read_text(encoding="utf-8")
