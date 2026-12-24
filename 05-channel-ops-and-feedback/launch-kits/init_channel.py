#!/usr/bin/env python3
"""One-command Channel Initializer for 05-channel-ops-and-feedback/launch-kits/.

Clones `01-skills-and-governance/channels/_template/` into `channels/<channel_id>/`,
updates `brand-dna.json`, `voice-config.json`, `seo-template.json`, copies `voice.md`,
and generates `05-channel-ops-and-feedback/launch-kits/<channel_id>/LAUNCH_CHECKLIST.md`
tailored for either a brand-new channel or an existing channel (`--existing`).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent


def init_channel(
    channel_id: str,
    *,
    language: str,
    aspect_ratio: str,
    existing: bool = False,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Path]:
    if language not in {"vi", "en"}:
        raise ValueError("language must be 'vi' or 'en'")
    if aspect_ratio not in {"16:9", "9:16"}:
        raise ValueError("aspect_ratio must be '16:9' or '9:16'")

    template_dir = project_root / "01-skills-and-governance" / "channels" / "_template"
    target_channel_dir = project_root / "01-skills-and-governance" / "channels" / channel_id
    launch_dir = project_root / "05-channel-ops-and-feedback" / "launch-kits" / channel_id

    if not template_dir.is_dir():
        raise FileNotFoundError(f"Channel template not found at {template_dir}")

    target_channel_dir.mkdir(parents=True, exist_ok=True)
    launch_dir.mkdir(parents=True, exist_ok=True)

    # 1. brand-dna.json
    brand: dict[str, Any] = json.loads((template_dir / "brand-dna.json").read_text(encoding="utf-8"))
    brand["channel_id"] = channel_id
    brand["language"] = language
    brand["aspect_ratio"] = aspect_ratio
    (target_channel_dir / "brand-dna.json").write_text(
        json.dumps(brand, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 2. voice-config.json
    voice: dict[str, Any] = json.loads((template_dir / "voice-config.json").read_text(encoding="utf-8"))
    voice["channel_id"] = channel_id
    voice["language"] = language
    voice["active_engine"] = "vieneu-tts" if language == "vi" else "kokoro"
    (target_channel_dir / "voice-config.json").write_text(
        json.dumps(voice, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 3. seo-template.json
    seo: dict[str, Any] = json.loads((template_dir / "seo-template.json").read_text(encoding="utf-8"))
    seo["channel_id"] = channel_id
    (target_channel_dir / "seo-template.json").write_text(
        json.dumps(seo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 4. voice.md
    template_voice_md = template_dir / "voice.md"
    if template_voice_md.is_file():
        shutil.copy2(template_voice_md, target_channel_dir / "voice.md")

    # 5. LAUNCH_CHECKLIST.md
    mode_title = "KÊNH CÓ SẴN (--existing)" if existing else "KÊNH MỚI TẠO (NEW CHANNEL)"
    if existing:
        checklist_body = f"""# LAUNCH CHECKLIST — `{channel_id}` ({mode_title})

- **Ngôn ngữ:** `{language}` (`active_engine`: `{voice["active_engine"]}`)
- **Tỷ lệ khung hình:** `{aspect_ratio}`
- **Thư mục cấu hình:** `01-skills-and-governance/channels/{channel_id}/`

## Quy trình cắm kênh có sẵn (Khám bệnh trước — Sản xuất sau)
1. [ ] **Khám bệnh Audience Retention:** Xuất CSV Audience Retention từ YouTube Studio của 3 video gần nhất và chạy:
   ```powershell
   python 05-channel-ops-and-feedback/retention-feedback/run_retention_audit.py --csv <retention.csv> --episode-id {channel_id}_baseline
   ```
2. [ ] **Khóa văn phong (`voice.md`):** Trích transcript 3 video đạt hiệu suất tốt nhất trên kênh để điền chuẩn vào `01-skills-and-governance/channels/{channel_id}/voice.md`.
3. [ ] **Khóa bản sắc (`brand-dna.json`):** Kích hoạt Art Director (`03-art-director.md`) rà soát bảng màu phẳng, cặp font và motif theo đúng quy tắc tuần tự (`Taste Skill` -> `Hallmark` -> `unslop`).
4. [ ] **Chống trùng footprint (`seo-template.json`):** Viết riêng khung mô tả & lời kêu gọi hành động cho `{channel_id}`, không dùng chung boilerplate với kênh khác.
5. [ ] **Chạy thử tập đầu tiên xuyên 5 trạm** qua `03-local-bridge/pipeline-orchestrator/orchestrator.py` và duyệt 4 ảnh trong `qa_frames/` trước khi đăng.
"""
    else:
        checklist_body = f"""# LAUNCH CHECKLIST — `{channel_id}` ({mode_title})

- **Ngôn ngữ:** `{language}` (`active_engine`: `{voice["active_engine"]}`)
- **Tỷ lệ khung hình:** `{aspect_ratio}`
- **Thư mục cấu hình:** `01-skills-and-governance/channels/{channel_id}/`

## Quy trình khởi tạo & ngâm nuôi kênh mới
1. [ ] **Ngâm nuôi kênh (Warm-up 5–7 ngày):** Đăng nhập trên IP dân cư ổn định, tương tác tự nhiên với các kênh cùng ngách trước khi đăng video đầu tiên để tránh kẹt 0–200 view.
2. [ ] **Định hình giọng nói (`voice.md`):** Điền rõ chân dung 1 khán giả mục tiêu, từ cấm và nhịp thoại tại `01-skills-and-governance/channels/{channel_id}/voice.md`.
3. [ ] **Thiết kế bản sắc độc bản (`brand-dna.json`):** Kích hoạt Art Director (`03-art-director.md`) khóa bảng màu phẳng, font chữ, vùng an toàn phụ đề (`{aspect_ratio}`).
4. [ ] **Khóa cấu trúc SEO riêng (`seo-template.json`):** Thiết lập khung mô tả, 3–5 hashtag và mẫu bình luận ghim riêng biệt cho kênh.
5. [ ] **Chuẩn bị lô 3 tập đầu tiên:** Chạy xuyên 5 trạm qua `orchestrator.py`, kiểm tra `-map_metadata -1`, duyệt Visual QA trong `qa_frames/` và đăng đều theo lịch tuần.
"""

    checklist_path = launch_dir / "LAUNCH_CHECKLIST.md"
    checklist_path.write_text(checklist_body, encoding="utf-8")

    return {
        "channel_dir": target_channel_dir,
        "launch_dir": launch_dir,
        "checklist": checklist_path,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize a new or existing channel profile & launch kit.")
    parser.add_argument("--channel-id", required=True, help="Unique channel ID (e.g. ch_vi_finance_01)")
    parser.add_argument("--language", choices=["vi", "en"], required=True)
    parser.add_argument("--aspect-ratio", choices=["16:9", "9:16"], required=True)
    parser.add_argument("--existing", action="store_true", help="Mark as an existing channel (retention audit first).")
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args(argv)

    res = init_channel(
        args.channel_id,
        language=args.language,
        aspect_ratio=args.aspect_ratio,
        existing=args.existing,
        project_root=args.project_root.resolve(),
    )
    print(f"[init_channel] Channel profile created: {res['channel_dir']}")
    print(f"[init_channel] Launch checklist created: {res['checklist']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
