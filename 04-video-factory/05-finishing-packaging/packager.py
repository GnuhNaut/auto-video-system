#!/usr/bin/env python3
"""Stage 5: Finishing, FFmpeg Post-Production (NVENC/x264 + Auto-Ducking + -map_metadata -1),
Raw SEO Packaging, Official Chapters, and Audit Log Generation.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
AUDIO_DIR = PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync"
CHAPTERS_PY = (
    PROJECT_ROOT
    / "01-skills-and-governance"
    / "skills-official"
    / "youtube-agent-skill"
    / "skills"
    / "yt-chapters"
    / "chapters.py"
)

for p in (str(SCHEMAS_DIR), str(AUDIO_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from audio_processor import ensure_sports_pulse_bgm, load_audio_profile  # noqa: E402
from models import AudioMetrics, AuditLogDocument, ScriptDocument, TimelineDocument, TopicBrief  # noqa: E402
from tts_adapter import load_voice_config  # noqa: E402


def slugify_title(title: str, fallback: str = "episode") -> str:
    """Convert Vietnamese/English title into a clean lowercase ASCII SEO slug."""
    text = title.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", text)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")
    return slug[:80] or fallback


def load_seo_template(channel_id: str, project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    channels_dir = project_root / "01-skills-and-governance" / "channels"
    candidate = channels_dir / channel_id / "seo-template.json"
    if not candidate.is_file():
        candidate = channels_dir / "_template" / "seo-template.json"
    return json.loads(candidate.read_text(encoding="utf-8"))


def _ffmpeg_has_nvenc(ffmpeg_bin: str) -> bool:
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        return proc.returncode == 0 and "h264_nvenc" in (proc.stdout or "")
    except Exception:
        return False


def _run_ffmpeg_mux(
    ffmpeg_bin: str,
    raw_video: Path,
    voice_wav: Path,
    output_mp4: Path,
    *,
    bgm_path: Path | None,
    duck_cfg: dict[str, Any],
    sfx_events: list[dict[str, Any]] | None,
    fps: int,
    video_codec: str,
) -> subprocess.CompletedProcess[str]:
    cmd: list[str] = [ffmpeg_bin, "-y", "-hide_banner", "-i", str(raw_video), "-i", str(voice_wav)]

    use_bgm = bgm_path is not None and bgm_path.is_file() and bool(duck_cfg.get("enabled", True))
    next_input_idx = 2
    bgm_idx: int | None = None
    if use_bgm:
        assert bgm_path is not None
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
        bgm_idx = next_input_idx
        next_input_idx += 1

    # Collect existing SFX audio files from timeline.sfx_events
    valid_sfx: list[tuple[int, int, float]] = []
    for ev in sfx_events or []:
        sfx_path = Path(str(ev.get("sfx_tag", "")))
        if sfx_path.is_file():
            cmd.extend(["-i", str(sfx_path)])
            start_frame = int(ev.get("start_frame", 0))
            delay_ms = max(0, int(round((start_frame / float(max(1, fps))) * 1000)))
            vol_db = float(ev.get("volume_db", -6.0))
            valid_sfx.append((next_input_idx, delay_ms, vol_db))
            next_input_idx += 1

    if use_bgm or valid_sfx:
        filter_parts: list[str] = []
        mix_labels: list[str] = []

        if use_bgm and bgm_idx is not None:
            bgm_base_db = float(duck_cfg.get("bgm_base_db", -22.0))
            attack_ms = int(duck_cfg.get("attack_ms", 40))
            release_ms = int(duck_cfg.get("release_ms", 250))
            filter_parts.append(f"[{bgm_idx}:a]volume={bgm_base_db}dB[bgm_lvl]")
            filter_parts.append("[1:a]asplit=2[v_sc][v_mix]")
            filter_parts.append(
                f"[bgm_lvl][v_sc]sidechaincompress=threshold=0.04:ratio=6:attack={attack_ms}:release={release_ms}[bgm_ducked]"
            )
            mix_labels.extend(["[v_mix]", "[bgm_ducked]"])
        else:
            mix_labels.append("[1:a]")

        for k, (in_idx, delay_ms, vol_db) in enumerate(valid_sfx):
            lbl = f"sfx{k}"
            filter_parts.append(
                f"[{in_idx}:a]adelay={delay_ms}|{delay_ms},volume={vol_db}dB[{lbl}]"
            )
            mix_labels.append(f"[{lbl}]")

        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=2:normalize=0[aout]"
        )
        cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "0:v:0", "-map", "[aout]"])
    else:
        cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])

    if video_codec == "h264_nvenc":
        cmd.extend(["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20"])
    else:
        cmd.extend(["-c:v", "libx264", "-preset", "medium", "-crf", "20"])

    cmd.extend(
        [
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            str(output_mp4),
        ]
    )
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def mux_final_video(
    raw_video: Path,
    voice_wav: Path,
    output_mp4: Path,
    *,
    bgm_path: Path | None = None,
    duck_cfg: dict[str, Any] | None = None,
    sfx_events: list[dict[str, Any]] | None = None,
    fps: int = 30,
    prefer_nvenc: bool = True,
) -> str:
    """Mux final video with NVENC (auto-fallback to libx264), BGM auto-ducking, SFX mixing, and -map_metadata -1."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH")

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    duck = duck_cfg or {}

    if prefer_nvenc and _ffmpeg_has_nvenc(ffmpeg_bin):
        proc = _run_ffmpeg_mux(
            ffmpeg_bin,
            raw_video,
            voice_wav,
            output_mp4,
            bgm_path=bgm_path,
            duck_cfg=duck,
            sfx_events=sfx_events,
            fps=fps,
            video_codec="h264_nvenc",
        )
        if proc.returncode == 0 and output_mp4.is_file() and output_mp4.stat().st_size > 0:
            return "h264_nvenc"

    proc = _run_ffmpeg_mux(
        ffmpeg_bin,
        raw_video,
        voice_wav,
        output_mp4,
        bgm_path=bgm_path,
        duck_cfg=duck,
        sfx_events=sfx_events,
        fps=fps,
        video_codec="libx264",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg final mux failed: {(proc.stderr or proc.stdout).strip()[:400]}")
    return "libx264"


def _run_official_chapters(srt_path: Path) -> list[dict[str, Any]]:
    """Invoke official youtube-agent-skill chapters.py --json for 16:9 videos.

    Only returns chapters when chapters.py validates them (`valid == True`).
    """
    if not CHAPTERS_PY.is_file() or not srt_path.is_file():
        return []
    proc = subprocess.run(
        [sys.executable, str(CHAPTERS_PY), str(srt_path), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        return []
    try:
        data = json.loads(proc.stdout)
        if data.get("valid") is True:
            return list(data.get("chapters") or [])
        return []
    except json.JSONDecodeError:
        return []


def _extract_thumbnail(episode_dir: Path, final_mp4: Path, thumb_png: Path) -> Path:
    """Prefer dedicated cover `assets/cover_final.png`, then QA frames, else grab frame via FFmpeg."""
    cover_final = episode_dir / "assets" / "cover_final.png"
    if cover_final.is_file() and cover_final.stat().st_size > 1024:
        shutil.copy2(cover_final, thumb_png)
        return thumb_png

    qa_dir = episode_dir / "qa_frames"
    for candidate_name in ("qa_01_hook_3s.png", "qa_00_start.png"):
        cand = qa_dir / candidate_name
        if cand.is_file():
            shutil.copy2(cand, thumb_png)
            return thumb_png

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH for thumbnail extraction")
    proc = subprocess.run(
        [ffmpeg_bin, "-y", "-hide_banner", "-i", str(final_mp4), "-frames:v", "1", str(thumb_png)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Thumbnail extraction failed: {(proc.stderr or proc.stdout).strip()[:300]}")
    return thumb_png


def _entity_to_hashtag(raw: str) -> str:
    """Convert an entity label like 'PREMIER LEAGUE · BOXING DAY' or 'MAN CITY' into '#PremierLeague' / '#ManCity'."""
    primary = re.split(r"[·|:\-–—]", str(raw or ""), maxsplit=1)[0].strip()
    if not primary:
        return ""
    text = primary.replace("đ", "d").replace("Đ", "D")
    ascii_only = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    tokens = re.findall(r"[A-Za-z0-9]+", ascii_only)
    if not tokens:
        return ""
    camel = "".join(t.upper() if len(t) <= 4 and t.isupper() and len(tokens) == 1 else t.capitalize() for t in tokens)
    return f"#{camel}" if len(camel) >= 2 else ""


def _derive_entity_hashtags(script: ScriptDocument) -> list[str]:
    """Derive up to 3 high-signal entity hashtags (league + home/away teams) from cover_data."""
    cover = script.cover_data or {}
    if not isinstance(cover, dict):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for key in ("league", "home_team", "away_team"):
        tag = _entity_to_hashtag(str(cover.get(key) or ""))
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out[:3]


def _build_clean_caption_block(script: ScriptDocument, seo_tpl: dict[str, Any]) -> str:
    """Build concise Reels caption + entity/niche hashtags (zero internal channel_id, zero legacy bullet dump)."""
    max_tags = int(seo_tpl.get("hashtags", {}).get("max_count", 5))
    auto_entities = bool(
        (seo_tpl.get("reels_caption_rules") or {}).get("auto_entity_hashtags_from_cover", False)
    )
    merged_tags: list[str] = []
    seen: set[str] = set()
    if auto_entities:
        for tag in _derive_entity_hashtags(script):
            if tag.lower() not in seen:
                seen.add(tag.lower())
                merged_tags.append(tag)
    for raw_t in seo_tpl.get("hashtags", {}).get("always_include") or []:
        t = str(raw_t).strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            merged_tags.append(t)
    niche_tags = merged_tags[:max_tags]
    if not niche_tags:
        niche_tags = [t for t in _build_hashtags(script, seo_tpl) if t.lower() != "#shorts"][:4]

    raw_caption = (script.caption_body or "").strip()
    if not raw_caption:
        hook_line = script.scenes[0].text.strip()
        close_line = script.scenes[-1].text.strip() if len(script.scenes) > 1 else ""
        raw_caption = f"{hook_line}\n{close_line}".strip()

    display_name = str(seo_tpl.get("channel_display_name") or "").strip()
    if script.channel_id and "_" in script.channel_id and script.channel_id in raw_caption:
        raw_caption = raw_caption.replace(script.channel_id, display_name or "kênh").strip()

    has_hashtags = bool(re.search(r"(?:^|\s)#[a-zA-Z0-9_]+", raw_caption))
    return raw_caption if has_hashtags else f"{raw_caption}\n\n{' '.join(niche_tags)}"


def _build_facebook_post_text(
    script: ScriptDocument,
    seo_tpl: dict[str, Any],
    *,
    pinned_comment: str,
    mp4_name: str,
    png_name: str,
) -> str:
    """Build ready-to-paste `facebook_post.txt` with zero internal channel_id or bulleted card dumps."""
    caption_block = _build_clean_caption_block(script, seo_tpl)
    display_name = str(seo_tpl.get("channel_display_name") or "").strip()
    clean_pinned = pinned_comment.strip()
    if script.channel_id and "_" in script.channel_id and script.channel_id in clean_pinned:
        clean_pinned = clean_pinned.replace(script.channel_id, display_name or "kênh")

    return (
        "=== CAPTION REELS ===\n"
        f"{caption_block.strip()}\n\n"
        "=== BÌNH LUẬN GHIM ===\n"
        f"{clean_pinned}\n\n"
        "=== TỆP ĐĂNG TẢI ===\n"
        f"Video: {mp4_name}\n"
        f"Ảnh bìa: {png_name}\n"
    )


def _build_hashtags(script: ScriptDocument, seo_tpl: dict[str, Any]) -> list[str]:
    cfg = seo_tpl.get("hashtags", {})
    min_c = int(cfg.get("min_count", 3))
    max_c = int(cfg.get("max_count", 5))
    auto_entities = bool(
        (seo_tpl.get("reels_caption_rules") or {}).get("auto_entity_hashtags_from_cover", False)
    )
    tags: list[str] = []
    seen: set[str] = set()
    if auto_entities:
        for tag in _derive_entity_hashtags(script):
            if tag.lower() not in seen:
                seen.add(tag.lower())
                tags.append(tag)
    for raw_t in cfg.get("always_include", []):
        t = str(raw_t).strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            tags.append(t)

    # Derive clean non-stuffed hashtags from title keywords & format
    if script.aspect_ratio == "9:16" and not auto_entities and "#shorts" not in seen:
        tags.append("#shorts")
        seen.add("#shorts")
    words = re.findall(r"[a-zA-Z0-9]+", slugify_title(script.title).replace("-", " "))
    for w in words:
        if len(w) >= 4:
            tag = f"#{w.lower()}"
            if tag.lower() not in seen:
                seen.add(tag.lower())
                tags.append(tag)
        if len(tags) >= max_c:
            break
    defaults = ["#youtube", "#creator", "#content", "#strategy", "#tips"]
    for d in defaults:
        if len(tags) >= min_c:
            break
        if d.lower() not in seen:
            seen.add(d.lower())
            tags.append(d)
    return tags[:max_c]


def run_finishing_stage(
    episode_dir: Path,
    *,
    prefer_nvenc: bool = True,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Execute Stage 5 (05_finishing): mux final video, SEO packaging, chapters, and audit_log.json."""
    script = ScriptDocument.model_validate(
        json.loads((episode_dir / "script.json").read_text(encoding="utf-8"))
    )
    timeline = TimelineDocument.model_validate(
        json.loads((episode_dir / "timeline.json").read_text(encoding="utf-8"))
    )

    brief_path = episode_dir / "topic_brief.json"
    source_outlier_id = script.episode_id
    if brief_path.is_file():
        brief = TopicBrief.model_validate(json.loads(brief_path.read_text(encoding="utf-8")))
        source_outlier_id = brief.source_outlier_id

    voice_cfg = load_voice_config(script.channel_id, project_root=project_root)
    audio_profile = load_audio_profile(script.channel_id, project_root=project_root)
    seo_tpl = load_seo_template(script.channel_id, project_root=project_root)

    slug = slugify_title(script.title or script.episode_id, fallback=script.episode_id)
    out_dir = episode_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_video = episode_dir / "assets" / "raw_video.mp4"
    voice_clean = episode_dir / "assets" / "voice_clean.wav"
    final_mp4 = out_dir / f"{slug}.mp4"
    thumb_png = out_dir / f"{slug}.png"
    final_srt = out_dir / f"{slug}.srt"

    bgm_path = Path(timeline.bgm_path) if timeline.bgm_path else None
    bgm_file = str(audio_profile.get("bgm_file") or "").strip()
    bgm_mode = str(audio_profile.get("bgm_mode") or "ambient").lower()
    if bgm_file and (project_root / "_runtime" / "media-library" / "bgm" / bgm_file).is_file():
        bgm_path = project_root / "_runtime" / "media-library" / "bgm" / bgm_file
    elif bgm_mode == "sports_pulse":
        bgm_path = ensure_sports_pulse_bgm(project_root)
    elif bgm_path is None or not bgm_path.is_file():
        default_bgm = project_root / "_runtime" / "media-library" / "bgm" / "ambient_pad.wav"
        fallback_bgm = Path(r"E:\Workspace\fairuse\data\bgm\ambient_pad.wav")
        if not default_bgm.is_file() and fallback_bgm.is_file():
            default_bgm.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fallback_bgm, default_bgm)
        if default_bgm.is_file():
            bgm_path = default_bgm

    duck_cfg = dict(voice_cfg.get("auto_ducking", {}))
    if "bgm_base_db" in audio_profile:
        duck_cfg["bgm_base_db"] = float(audio_profile["bgm_base_db"])

    sfx_enabled = bool(audio_profile.get("enable_sfx", voice_cfg.get("enable_sfx", True)))
    sfx_dicts = [ev.model_dump() for ev in timeline.sfx_events] if sfx_enabled else []
    codec_used = mux_final_video(
        raw_video,
        voice_clean,
        final_mp4,
        bgm_path=bgm_path,
        duck_cfg=duck_cfg,
        sfx_events=sfx_dicts,
        fps=timeline.fps,
        prefer_nvenc=prefer_nvenc,
    )

    _extract_thumbnail(episode_dir, final_mp4, thumb_png)

    # Move/rename Stage 2 .srt to <slug>.srt so output/ never keeps duplicate .srt files
    stage2_srt = out_dir / f"{script.episode_id}.srt"
    if stage2_srt.is_file() and stage2_srt.resolve() != final_srt.resolve():
        shutil.move(str(stage2_srt), str(final_srt))

    # Official chapters.py for 16:9 long-form videos
    chapters: list[dict[str, Any]] = []
    if script.aspect_ratio == "16:9" and final_srt.is_file():
        chapters = _run_official_chapters(final_srt)

    hashtags = _build_hashtags(script, seo_tpl)
    chapters_block = ""
    if chapters:
        chapters_block = "Chapters:\n" + "\n".join(f"{c['label']} {c['draft_title']}" for c in chapters)

    # When `script.caption_body` is provided, use it directly (+ niche hashtags) for BOTH
    # `facebook_post.txt` and `metadata.json["description"]`, removing legacy bullet dumps.
    if (script.caption_body or "").strip():
        clean_desc = _build_clean_caption_block(script, seo_tpl).strip()
        description = f"{clean_desc}\n\n{chapters_block}".strip() if chapters_block else clean_desc
    else:
        takeaway_lines: list[str] = []
        for s in script.scenes[:4]:
            label = (s.on_screen_text or "").strip()
            if not label and not s.visual_cue.strip().lower().startswith(("footage:", "comfyui:")):
                label = s.visual_cue.strip()
            if label:
                takeaway_lines.append(f"- {label}")
        takeaways = "\n".join(takeaway_lines)
        channel_label = str(seo_tpl.get("channel_display_name") or "").strip() or script.channel_id
        sections_tpl = seo_tpl.get("description_template", {}).get("sections", [])
        rendered_sections: list[str] = []
        replacements = {
            "{episode_hook_summary}": script.scenes[0].text.strip(),
            "{key_takeaways_bullets}": takeaways,
            "{channel_specific_cta}": f"Theo dõi {channel_label} để nhận phân tích chiến thuật thực chiến mỗi tuần."
            if script.language.startswith("vi")
            else f"Follow {channel_label} for weekly tactical breakdowns.",
            "{hashtags}": " ".join(hashtags),
        }
        for sec in sections_tpl:
            val = str(sec)
            for k, v in replacements.items():
                val = val.replace(k, v)
            rendered_sections.append(val)
        if chapters_block:
            rendered_sections.insert(2 if len(rendered_sections) >= 2 else len(rendered_sections), chapters_block)
        description = "\n".join(rendered_sections).strip()

    tpl_pinned = str(seo_tpl.get("pinned_comment_template") or "").strip()
    if script.pinned_comment and script.pinned_comment.strip():
        pinned_comment = script.pinned_comment.strip()
    elif tpl_pinned and "{" not in tpl_pinned:
        pinned_comment = tpl_pinned
    else:
        pinned_comment = (
            f"Bạn dự đoán cục diện trận '{script.title}' sẽ diễn ra thế nào? Bình luận góc nhìn của bạn bên dưới."
            if script.language.startswith("vi")
            else f"What is your take on '{script.title}'? Drop your prediction below."
        )

    fb_post_path = out_dir / "facebook_post.txt"
    fb_post_text = _build_facebook_post_text(
        script,
        seo_tpl,
        pinned_comment=pinned_comment,
        mp4_name=final_mp4.name,
        png_name=thumb_png.name,
    )
    fb_post_path.write_text(fb_post_text, encoding="utf-8")

    metadata = {
        "schema_version": "1.0",
        "episode_id": script.episode_id,
        "channel_id": script.channel_id,
        "slug": slug,
        "title": script.title,
        "thumbnail_text": script.thumbnail_text,
        "aspect_ratio": script.aspect_ratio,
        "language": script.language,
        "description": description,
        "hashtags": hashtags,
        "pinned_comment": pinned_comment,
        "chapters": chapters,
        "files": {
            "video": str(final_mp4),
            "thumbnail": str(thumb_png),
            "subtitles": str(final_srt) if final_srt.is_file() else None,
            "facebook_post": str(fb_post_path),
        },
        "encoder_used": codec_used,
        "metadata_stripped": True,
    }
    metadata_path = out_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Build validated audit_log.json
    gate_report_path = episode_dir / "script_gate_report.json"
    gate_report = json.loads(gate_report_path.read_text(encoding="utf-8")) if gate_report_path.is_file() else {}
    state_path = episode_dir / "state.json"
    state_data = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}

    title_issues = (gate_report.get("title_lint_result") or {}).get("issues") or []
    title_lint_ok = not any(code in {"duplicate", "thumb-length", "length", "shouting"} for code, _ in title_issues)
    loop_ok = bool((gate_report.get("loop_check") or {}).get("passed", script.loop_check_passed))
    hook_verdict = float((gate_report.get("hook_result") or {}).get("verdict", script.hook_score))

    audio_stage_out = (state_data.get("stages") or {}).get("02_audio_sync", {}).get("outputs", {})
    raw_audio_metrics = audio_stage_out.get("audio_metrics")
    if raw_audio_metrics:
        audio_metrics = AudioMetrics.model_validate(raw_audio_metrics)
    else:
        audio_metrics = AudioMetrics(
            integrated_lufs=-14.0,
            true_peak_dbtp=-1.0,
            duration_sec=max(0.1, timeline.total_frames / float(timeline.fps)),
            metadata_stripped=True,
        )

    qa_dir = episode_dir / "qa_frames"
    qa_flags: list[str] = []
    if not qa_dir.is_dir() or len(list(qa_dir.glob("*.png"))) < 4:
        qa_flags.append("missing_qa_frames")

    audit_log = AuditLogDocument(
        episode_id=script.episode_id,
        source_outlier_id=source_outlier_id,
        hook_formula_id=script.hook_formula_id,
        hook_score=hook_verdict,
        title_thumb_lint_passed=title_lint_ok,
        loop_check_passed=loop_ok,
        visual_qa_flags=qa_flags,
        audio_metrics=audio_metrics,
    )
    audit_log_path = out_dir / "audit_log.json"
    audit_log_path.write_text(audit_log.model_dump_json(indent=2) + "\n", encoding="utf-8")

    return {
        "slug": slug,
        "video_mp4": str(final_mp4),
        "thumbnail_png": str(thumb_png),
        "srt_path": str(final_srt) if final_srt.is_file() else None,
        "facebook_post_txt": str(fb_post_path),
        "metadata_json": str(metadata_path),
        "audit_log_json": str(audit_log_path),
        "encoder_used": codec_used,
        "chapters_count": len(chapters),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 5 Finishing & SEO Packaging.")
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--no-nvenc", action="store_true", help="Force CPU libx264 encoder.")
    args = parser.parse_args(argv)

    res = run_finishing_stage(args.episode_dir.resolve(), prefer_nvenc=not args.no_nvenc)
    print(f"[packager] Packaged {res['video_mp4']} (encoder={res['encoder_used']}, audit={res['audit_log_json']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
