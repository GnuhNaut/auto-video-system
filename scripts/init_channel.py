#!/usr/bin/env python3
"""Initialize a new isolated channel scaffold from `01-skills-and-governance/channels/_template/`.

Automatically provisions:
- `brand-dna.json` (declaring mandatory 2-Composition contract: `Main` + `Cover`)
- `voice-config.json`, `audio-profile.json`, `pronunciation-map.json`, `dossier-template.json`
- `seo-template.json`, `voice.md`
- `_runtime/media-library/badges/<channel_id>/`
- `05-channel-ops-and-feedback/launch-kits/<channel_id>/LAUNCH_CHECKLIST.md`
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def init_channel(
    channel_id: str,
    *,
    language: str = "vi",
    aspect_ratio: str = "9:16",
    display_name: str = "",
    cover_composition: str = "FootballCover",
    project_root: Path = PROJECT_ROOT,
) -> Path:
    channels_dir = project_root / "01-skills-and-governance" / "channels"
    template_dir = channels_dir / "_template"
    target_dir = channels_dir / channel_id
    target_dir.mkdir(parents=True, exist_ok=True)

    for src in template_dir.iterdir():
        if not src.is_file():
            continue
        dst = target_dir / src.name
        if not dst.exists():
            shutil.copy2(src, dst)

    resolved_name = display_name.strip() or channel_id

    # Update JSON configs with channel identity & mandatory 2-Composition contract
    for fname in (
        "brand-dna.json",
        "voice-config.json",
        "seo-template.json",
        "pronunciation-map.json",
        "dossier-template.json",
    ):
        fpath = target_dir / fname
        if not fpath.is_file():
            continue
        data = json.loads(fpath.read_text(encoding="utf-8"))
        data["channel_id"] = channel_id
        if fname == "brand-dna.json":
            data["language"] = language
            data["aspect_ratio"] = aspect_ratio
            data["composition_contract"] = {
                "main": "AutoVideoMain",
                "cover": cover_composition,
                "require_dedicated_cover": True,
            }
        elif fname == "voice-config.json":
            data["language"] = language
            data["active_engine"] = "vieneu-tts" if language.startswith("vi") else "kokoro"
        elif fname == "seo-template.json":
            data["channel_display_name"] = resolved_name
        elif fname == "pronunciation-map.json":
            data["enable_smart_vi_rules"] = language.startswith("vi")
        elif fname == "dossier-template.json":
            data["composition_contract"] = {
                "main_composition": "AutoVideoMain",
                "cover_composition": cover_composition,
            }
        fpath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Provision per-channel badges asset directory
    badges_dir = project_root / "_runtime" / "media-library" / "badges" / channel_id
    badges_dir.mkdir(parents=True, exist_ok=True)
    (badges_dir / ".gitkeep").touch(exist_ok=True)

    # Provision launch kit checklist
    kit_dir = project_root / "05-channel-ops-and-feedback" / "launch-kits" / channel_id
    kit_dir.mkdir(parents=True, exist_ok=True)
    checklist = kit_dir / "LAUNCH_CHECKLIST.md"
    if not checklist.exists():
        checklist.write_text(
            f"# Launch Checklist — `{channel_id}` ({resolved_name})\n\n"
            f"- Aspect ratio: `{aspect_ratio}` | Language: `{language}`\n"
            f"- Mandatory Compositions: `AutoVideoMain` + `{cover_composition}`\n"
            f"- Badges folder: `_runtime/media-library/badges/{channel_id}/`\n"
            f"- Quantitative QA Gate: `qa_validator.py` (7/7 PASS required before NVENC finish)\n",
            encoding="utf-8",
        )

    return target_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize a new channel from _template/.")
    parser.add_argument("--channel", required=True, help="Channel ID (e.g. tech_shorts_en)")
    parser.add_argument("--lang", default="vi", help="Language code (vi or en)")
    parser.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16")
    parser.add_argument("--display-name", default="", help="Human-facing channel display name")
    parser.add_argument("--cover-composition", default="FootballCover")
    args = parser.parse_args(argv)

    out = init_channel(
        args.channel,
        language=args.lang,
        aspect_ratio=args.aspect,
        display_name=args.display_name,
        cover_composition=args.cover_composition,
    )
    print(f"[init_channel] Provisioned channel scaffold: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
