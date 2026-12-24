#!/usr/bin/env python3
"""Retention Feedback Auditor for 05-channel-ops-and-feedback.

Directly invokes `01-skills-and-governance/skills-official/youtube-agent-skill/skills/yt-retention/retention.py --json`,
cross-references results against `audit_log.json` using the Error-Tracing Matrix in `04-auditor.md`,
and outputs a concise Markdown diagnostic report into `05-channel-ops-and-feedback/debug-reports/<episode_id>_debug.md`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
RETENTION_PY = (
    PROJECT_ROOT
    / "01-skills-and-governance"
    / "skills-official"
    / "youtube-agent-skill"
    / "skills"
    / "yt-retention"
    / "retention.py"
)
DEFAULT_REPORTS_DIR = PROJECT_ROOT / "05-channel-ops-and-feedback" / "debug-reports"

if str(SCHEMAS_DIR) not in sys.path:
    sys.path.insert(0, str(SCHEMAS_DIR))

from models import AuditLogDocument  # noqa: E402


def run_official_retention_reader(
    csv_path: Path,
    *,
    srt_path: Path | None = None,
    duration_sec: float | None = None,
) -> dict[str, Any]:
    if not RETENTION_PY.is_file():
        raise FileNotFoundError(f"Official retention.py not found: {RETENTION_PY}")
    args = [sys.executable, str(RETENTION_PY), str(csv_path), "--json"]
    if duration_sec is not None:
        args.extend(["--duration", str(duration_sec)])
    if srt_path and srt_path.is_file():
        args.extend(["--transcript", str(srt_path)])

    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"retention.py failed: {(proc.stderr or proc.stdout).strip()}")
    return json.loads(proc.stdout)


def diagnose_retention(
    retention_data: dict[str, Any],
    audit_log: AuditLogDocument | None = None,
) -> list[dict[str, str]]:
    """Map retention signals + audit_log.json to concrete fixes via 04-auditor.md Error-Tracing Matrix."""
    findings: list[dict[str, str]] = []

    hook_leak = float(retention_data.get("hook_leak", 0.0))
    cliffs = retention_data.get("cliffs") or []
    slide = float(retention_data.get("slide_per_unit", 0.0))
    said = retention_data.get("said") or {}

    if hook_leak >= 25.0:
        sev = "Nghiêm trọng (>= 40%)" if hook_leak >= 40.0 else "Rò rỉ (25–40%)"
        extra = ""
        if audit_log:
            extra = (
                f" (audit_log: formula=`{audit_log.hook_formula_id}`, "
                f"hook_score=`{audit_log.hook_score}`, loop_passed=`{audit_log.loop_check_passed}`)"
            )
        findings.append(
            {
                "symptom": f"Rớt người xem 0–30s: Hook Leak {hook_leak:.1f}% [{sev}]",
                "root_cause": f"Hook mở đầu yếu hoặc Seamless Loop gãy{extra}.",
                "owner": "Content Strategist (`02-strategist.md`)",
                "action": "Viết lại 15 giây mở đầu (xác nhận tiêu đề ngay câu 1, chấm lại qua `hookscore.py` >= 72).",
            }
        )

    if cliffs:
        top = cliffs[0]
        where = f"{top['at_seconds']}s" if top.get("at_seconds") is not None else f"vị trí {top['from']}"
        spoken = said.get(str(top["from"]), "")
        spoken_note = f" — Lời thoại tại mốc này: \"{spoken}\"" if spoken else ""
        findings.append(
            {
                "symptom": f"Đứt gãy đột ngột (Cliff): -{top['lost']}% tại {where}{spoken_note}",
                "root_cause": "Chuyển ý không dẫn dắt, lặp ý hoặc thiếu thay đổi hình ảnh (pattern interrupt).",
                "owner": "Content Strategist (`02-strategist.md`) & Art Director (`03-art-director.md`)",
                "action": "Cắt gọn đoạn dẫn dài tại mốc rơi, chèn pattern interrupt / callout card đúng giây xảy ra cliff.",
            }
        )

    if slide > 0.35:
        findings.append(
            {
                "symptom": f"Tụt đều giữa video (Slide): {slide:.3f}%/đơn vị",
                "root_cause": "Nhịp cắt (EDL) chậm hoặc đoạn thân bài dư thừa.",
                "owner": "Content Strategist (`02-strategist.md`)",
                "action": "Cắt ngắn nhịp dựng và kiểm tra lại báo cáo `deadair.py` thay vì viết lại toàn bộ nội dung.",
            }
        )

    if audit_log:
        if not audit_log.title_thumb_lint_passed:
            findings.append(
                {
                    "symptom": "Cảnh báo Packaging (CTR)",
                    "root_cause": "`audit_log.json` ghi nhận `title_thumb_lint_passed = false`.",
                    "owner": "Content Strategist (`02-strategist.md`)",
                    "action": "Chạy lại `title.py` tách biệt hoàn toàn text thumbnail và tiêu đề.",
                }
            )
        if audit_log.visual_qa_flags:
            findings.append(
                {
                    "symptom": f"Cảnh báo Visual QA / Mùi AI ({', '.join(audit_log.visual_qa_flags)})",
                    "root_cause": "Khung hình mẫu chưa đạt chuẩn `brand-dna.json` hoặc thiếu kiểm duyệt Visual QA.",
                    "owner": "Art Director (`03-art-director.md`)",
                    "action": "Chạy lại bước `unslop` trên template và duyệt đủ 4 ảnh trong `qa_frames/`.",
                }
            )
        lufs = audit_log.audio_metrics.integrated_lufs
        if not (-16.0 <= lufs <= -12.0) or not audit_log.audio_metrics.metadata_stripped:
            findings.append(
                {
                    "symptom": f"Lỗi kỹ thuật âm thanh/metadata (LUFS={lufs}, stripped={audit_log.audio_metrics.metadata_stripped})",
                    "root_cause": "Đầu ra Trạm 2/Trạm 5 lệch chuẩn phát sóng `-14 LUFS` hoặc chưa xóa metadata.",
                    "owner": "System Builder (`01-builder.md`)",
                    "action": "Kiểm tra lại cấu hình `loudnorm` 2-pass và cờ `-map_metadata -1`.",
                }
            )

    if not findings:
        findings.append(
            {
                "symptom": f"Retention ổn định (Hook Leak {hook_leak:.1f}%, không có cliff lớn)",
                "root_cause": "Nội dung & nhịp dựng đang giữ chân tốt; nếu view chưa bứt phá thì nút thắt nằm ở CTR/Packaging.",
                "owner": "Content Strategist (`02-strategist.md`)",
                "action": "Giữ nguyên cấu trúc kịch bản này, thử nghiệm A/B cặp Tiêu đề + Thumbnail mới bằng `/yt-package`.",
            }
        )

    return findings


def generate_retention_audit(
    csv_path: Path,
    *,
    srt_path: Path | None = None,
    audit_log_path: Path | None = None,
    duration_sec: float | None = None,
    episode_id: str | None = None,
    out_dir: Path | None = None,
) -> Path:
    audit_log: AuditLogDocument | None = None
    if audit_log_path and audit_log_path.is_file():
        audit_log = AuditLogDocument.model_validate(
            json.loads(audit_log_path.read_text(encoding="utf-8"))
        )
        if duration_sec is None:
            duration_sec = audit_log.audio_metrics.duration_sec

    ep_id = episode_id or (audit_log.episode_id if audit_log else csv_path.stem)
    retention_data = run_official_retention_reader(
        csv_path,
        srt_path=srt_path,
        duration_sec=duration_sec,
    )
    findings = diagnose_retention(retention_data, audit_log)

    lines = [
        f"# Retention Debug Report — `{ep_id}`",
        "",
        f"- **Thời gian tạo:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Nguồn CSV:** `{csv_path.name}` ({retention_data['points']} điểm dữ liệu, {retention_data['start']:.1f}% -> {retention_data['end']:.1f}%)",
        f"- **Hook Leak (0–30s):** `{retention_data['hook_leak']}%`",
        f"- **Slide giữa video:** `{retention_data['slide_per_unit']}%/đơn vị`",
        f"- **Số Cliff (> 0.8%):** `{len(retention_data.get('cliffs', []))}`",
        "",
        "## Ma trận truy vết lỗi & Ưu tiên hành động",
        "",
        "| Triệu chứng | Nguyên nhân gốc | Vai trò xử lý | Hành động khuyến nghị |",
        "| --- | --- | --- | --- |",
    ]
    for f in findings:
        lines.append(f"| {f['symptom']} | {f['root_cause']} | {f['owner']} | {f['action']} |")

    lines.extend(["", "## Ưu tiên sửa số 1 cho tập kế tiếp", "", f"- **{findings[0]['owner']}:** {findings[0]['action']}", ""])

    reports_dir = (out_dir or DEFAULT_REPORTS_DIR).resolve()
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / f"{ep_id}_debug.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Retention Reader audit and write Markdown debug report.")
    parser.add_argument("--csv", type=Path, required=True, help="YouTube Studio Audience Retention CSV export")
    parser.add_argument("--srt", type=Path, default=None, help="Optional .srt transcript to pinpoint spoken line at cliffs")
    parser.add_argument("--audit-log", type=Path, default=None, help="Optional audit_log.json from Stage 5")
    parser.add_argument("--duration", type=float, default=None, help="Video duration in seconds (optional)")
    parser.add_argument("--episode-id", type=str, default=None, help="Episode ID for report filename")
    parser.add_argument("--out-dir", type=Path, default=None, help="Override debug-reports output directory")
    args = parser.parse_args(argv)

    report = generate_retention_audit(
        args.csv.resolve(),
        srt_path=args.srt.resolve() if args.srt else None,
        audit_log_path=args.audit_log.resolve() if args.audit_log else None,
        duration_sec=args.duration,
        episode_id=args.episode_id,
        out_dir=args.out_dir.resolve() if args.out_dir else None,
    )
    print(f"[retention_audit] Report written to: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
