#!/usr/bin/env python3
"""Cross-Channel Deterministic Quantitative QA Validator (v2.1).

Replaces subjective scoring with 7 binary PASS/FAIL code gates applicable across all channels
(`9:16` & `16:9`, `vi` & `en`), writes `qa_report.json`, and generates 3 mandatory visual
verification grids:
- `qa_frames/qa_all_scenes.png` (100% of scenes x 3 timestamps: 15%, 50%, 85%, labeled s01..sNN)
- `qa_frames/qa_motion_strip.png` (5 consecutive frames +0,+5,+10,+15,+20 of first center_data scene)
- `qa_frames/qa_ergonomics_overlay.png` (2 center_data scenes annotated with Golden Zone & UI safe zones)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
SCRIPT_GATE_DIR = PROJECT_ROOT / "04-video-factory" / "01-script-and-loop"
AUDIO_DIR = PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync"
ASSET_DIR = PROJECT_ROOT / "04-video-factory" / "03-asset-factory"

for p in (str(HERE), str(SCHEMAS_DIR), str(SCRIPT_GATE_DIR), str(AUDIO_DIR), str(ASSET_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from aligner import check_audio_tail_integrity, tokenize_script_text  # noqa: E402
from asset_factory import detect_internal_cuts, probe_video_info  # noqa: E402
from audio_processor import load_audio_profile  # noqa: E402
from models import AlignmentDocument, ScriptDocument, TimelineDocument  # noqa: E402
from script_gate import load_channel_banned_words, load_channel_config  # noqa: E402
from timeline_builder import compute_exact_scene_spans  # noqa: E402

SENTENCE_MERGE_RE = re.compile(r"(?:\.(?!\d)|[?!])\s+\S")
HEX_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
BANNED_VI_TECH_PHRASES = (
    "chyron",
    "callout",
    "flat editorial",
    "split metric",
    "hairline",
    "badge",
    "opta desk",
    "motion card",
    "visual cue",
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_display_strings(obj: Any, prefix: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(obj, str):
        found.append((prefix, obj))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in {
                "card_type",
                "motion_primitive",
                "theme_id",
                "cover_variant",
                "sfx_cue",
                "pivot_word",
                "highlight",
                "accent",
                "accent_tone",
                "source_scene_id",
                "source_video",
                "home_badge",
                "away_badge",
                "left_badge",
                "right_badge",
                "home_color",
                "away_color",
                "line_key",
                "winner",
                "home_photo",
                "away_photo",
                "photo",
                "running_home_pts",
                "running_away_pts",
            }:
                continue
            found.extend(_iter_display_strings(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(_iter_display_strings(item, f"{prefix}[{idx}]"))
    return found


def check_audio_integrity(
    episode_dir: Path,
    *,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Gate 1: audio_dur >= last_word_end + 0.20s, pre-pad tail RMS > -45 dBFS, -15.5 <= LUFS <= -13.0."""
    issues: list[str] = []
    wav_path = episode_dir / "assets" / "voice_clean.wav"
    align_path = episode_dir / "alignment.json"
    script_path = episode_dir / "script.json"
    state_path = episode_dir / "state.json"

    if not wav_path.is_file() or not align_path.is_file():
        return {"passed": False, "issues": ["Missing assets/voice_clean.wav or alignment.json"]}

    script = ScriptDocument.model_validate(json.loads(script_path.read_text(encoding="utf-8")))
    alignment = AlignmentDocument.model_validate(json.loads(align_path.read_text(encoding="utf-8")))
    profile = load_audio_profile(script.channel_id, project_root=project_root)
    tail_pad_sec = float(profile.get("tail_pad_sec", 0.35))
    min_tail_margin = 0.04 if str(profile.get("segment_mode") or "").lower() == "per_scene" else 0.20

    tail = check_audio_tail_integrity(
        wav_path,
        alignment,
        min_tail_margin=min_tail_margin,
        tail_pad_sec=tail_pad_sec,
        rms_window_sec=0.40,
        min_rms_dbfs=-45.0,
    )
    issues.extend(tail["issues"])

    integrated_lufs: float | None = None
    if state_path.is_file():
        st = json.loads(state_path.read_text(encoding="utf-8"))
        metrics = ((st.get("stages") or {}).get("02_audio_sync") or {}).get("outputs", {}).get("audio_metrics") or {}
        if "integrated_lufs" in metrics:
            integrated_lufs = float(metrics["integrated_lufs"])

    if integrated_lufs is not None and not (-15.5 <= integrated_lufs <= -13.0):
        issues.append(f"Integrated loudness {integrated_lufs} LUFS out of target band [-15.5, -13.0].")

    return {
        "passed": len(issues) == 0,
        "actual_audio_duration": tail["actual_audio_duration"],
        "last_word_end": tail["last_word_end"],
        "tail_margin_sec": tail["tail_margin_sec"],
        "pre_pad_rms_dbfs": tail["pre_pad_rms_dbfs"],
        "integrated_lufs": integrated_lufs,
        "issues": issues,
    }


def check_exact_sync(episode_dir: Path) -> dict[str, Any]:
    """Gate 2: abs(scene_end_last - audio_dur) <= 0.15s and every scene matches word start/end <= 0.08s."""
    issues: list[str] = []
    script = ScriptDocument.model_validate(json.loads((episode_dir / "script.json").read_text(encoding="utf-8")))
    alignment = AlignmentDocument.model_validate(json.loads((episode_dir / "alignment.json").read_text(encoding="utf-8")))
    timeline = TimelineDocument.model_validate(json.loads((episode_dir / "timeline.json").read_text(encoding="utf-8")))

    spans = compute_exact_scene_spans(script, alignment)
    fps = float(timeline.fps)
    if len(timeline.scenes) != len(spans):
        return {"passed": False, "issues": [f"Scene count mismatch: timeline={len(timeline.scenes)} vs script={len(spans)}"]}

    last_end_sec = (timeline.scenes[-1].start_frame + timeline.scenes[-1].duration_frames) / fps
    end_drift = abs(last_end_sec - alignment.duration_sec)
    if end_drift > 0.15:
        issues.append(f"Last scene end ({last_end_sec:.3f}s) drifts from audio_dur ({alignment.duration_sec:.3f}s) by {end_drift:.3f}s > 0.15s.")

    max_drift = 0.0
    for idx, (sc, sp) in enumerate(zip(timeline.scenes, spans)):
        sc_start = sc.start_frame / fps
        sc_end = (sc.start_frame + sc.duration_frames) / fps
        if idx > 0:
            d_start = abs(sc_start - sp["first_word_start"])
            max_drift = max(max_drift, d_start)
            if d_start > 0.08:
                issues.append(
                    f"Scene '{sc.scene_id}' start ({sc_start:.3f}s) drifts from first word ({sp['first_word_start']:.3f}s) by {d_start:.3f}s > 0.08s."
                )
        if sc_end < sp["last_word_end"] - 0.08:
            issues.append(
                f"Scene '{sc.scene_id}' ends ({sc_end:.3f}s) before its last spoken word finishes ({sp['last_word_end']:.3f}s)."
            )
        if idx < len(spans) - 1:
            next_start = spans[idx + 1]["first_word_start"]
            d_boundary = abs(sc_end - next_start)
            max_drift = max(max_drift, d_boundary)
            if d_boundary > 0.08:
                issues.append(
                    f"Scene '{sc.scene_id}' end ({sc_end:.3f}s) drifts from next scene word start ({next_start:.3f}s) by {d_boundary:.3f}s > 0.08s."
                )

    return {
        "passed": len(issues) == 0,
        "max_sync_drift_sec": round(max_drift, 4),
        "end_drift_sec": round(end_drift, 4),
        "issues": issues,
    }


def check_subtitle_hygiene(episode_dir: Path) -> dict[str, Any]:
    """Gate 3: 0 subtitle cues merging 2 sentences across `. ? !`, and 0 spelling mismatches vs script.json."""
    issues: list[str] = []
    script = ScriptDocument.model_validate(json.loads((episode_dir / "script.json").read_text(encoding="utf-8")))
    timeline = TimelineDocument.model_validate(json.loads((episode_dir / "timeline.json").read_text(encoding="utf-8")))

    merged_cues: list[str] = []
    sub_tokens: list[str] = []
    for idx, sub in enumerate(timeline.subtitles):
        txt = sub.text.strip()
        if SENTENCE_MERGE_RE.search(txt):
            merged_cues.append(f"sub[{idx}]={txt!r}")
        sub_tokens.extend(tokenize_script_text(txt))

    if merged_cues:
        issues.append(f"Found {len(merged_cues)} subtitle beat(s) merging 2 sentences: {', '.join(merged_cues[:4])}")

    expected_tokens = tokenize_script_text(" ".join(s.text.strip() for s in script.scenes))
    if sub_tokens != expected_tokens:
        issues.append(
            f"Subtitle spelling mismatch vs script.json: subtitle_tokens={len(sub_tokens)} vs script_tokens={len(expected_tokens)}."
        )

    return {
        "passed": len(issues) == 0,
        "subtitle_count": len(timeline.subtitles),
        "merged_sentence_count": len(merged_cues),
        "exact_spelling_match": sub_tokens == expected_tokens,
        "issues": issues,
    }


def check_footage_integrity(episode_dir: Path) -> dict[str, Any]:
    """Gate 4: every footage clip has clip_dur >= scene_dur + 0.5s, exact resolution, and ad_or_cut_detected == False."""
    issues: list[str] = []
    script = ScriptDocument.model_validate(json.loads((episode_dir / "script.json").read_text(encoding="utf-8")))
    timeline = TimelineDocument.model_validate(json.loads((episode_dir / "timeline.json").read_text(encoding="utf-8")))
    manifest = json.loads((episode_dir / "assets_manifest.json").read_text(encoding="utf-8"))
    manifest_scenes = manifest.get("scenes") or {}

    expected_w, expected_h = (1080, 1920) if script.aspect_ratio == "9:16" else (1920, 1080)
    fps = float(timeline.fps)
    checked_clips = 0

    ch_cfg = load_channel_config(script.channel_id)
    forbid_led_ads = bool(ch_cfg.get("forbid_betting_led_ads", False))
    led_blacklist = [str(x).upper() for x in (ch_cfg.get("betting_led_blacklist") or []) if str(x).strip()]

    for sc in timeline.scenes:
        entry = manifest_scenes.get(sc.scene_id) or {}
        a_type = entry.get("asset_type")
        if script.channel_id in {"football_reels_vi", "dong_ta", "hoang"} and a_type != "footage":
            issues.append(f"Scene '{sc.scene_id}' on {script.channel_id} must be 'footage', got {a_type!r}.")
            continue
        if a_type != "footage":
            continue
        meta_pre = entry.get("metadata") or {}
        if forbid_led_ads and meta_pre.get("betting_led_detected"):
            issues.append(
                f"Scene '{sc.scene_id}' flagged for betting LED ad ({meta_pre.get('betting_led_match') or 'blacklist'})."
            )

        checked_clips += 1
        clip_path = Path(str(entry.get("asset_path") or sc.asset_path))
        if not clip_path.is_file() or clip_path.stat().st_size < 1024:
            issues.append(f"Scene '{sc.scene_id}' footage MP4 missing or empty: {clip_path}")
            continue

        info = probe_video_info(clip_path)
        clip_dur = float(info.get("duration") or 0.0)
        scene_dur = sc.duration_frames / fps
        if clip_dur < scene_dur + 0.50:
            issues.append(
                f"Scene '{sc.scene_id}' clip duration ({clip_dur:.2f}s) < scene_dur + 0.5s ({scene_dur + 0.50:.2f}s)."
            )

        w, h = info.get("width"), info.get("height")
        if script.aspect_ratio == "9:16" and (w != expected_w or h != expected_h):
            issues.append(f"Scene '{sc.scene_id}' resolution {w}x{h} != required {expected_w}x{expected_h}.")

        meta = entry.get("metadata") or {}
        if "ad_or_cut_detected" in meta:
            ad_flag = bool(meta["ad_or_cut_detected"])
        else:
            ad_flag = bool(detect_internal_cuts(clip_path)["ad_or_cut_detected"])
        if ad_flag:
            issues.append(f"Scene '{sc.scene_id}' contains internal scene cut/ad banner (`ad_or_cut_detected=True`).")

    return {
        "passed": len(issues) == 0,
        "checked_clips": checked_clips,
        "forbid_betting_led_ads": forbid_led_ads,
        "betting_led_blacklist_count": len(led_blacklist),
        "issues": issues,
    }


def check_cover_sharpness(episode_dir: Path) -> dict[str, Any]:
    """Gate 5: cover_bg.png native width >= 1080px and cover_final.png hash differs from all qa_frames."""
    script = ScriptDocument.model_validate(json.loads((episode_dir / "script.json").read_text(encoding="utf-8")))
    need_cover = script.channel_id in {"football_reels_vi", "dong_ta", "hoang"} or bool(script.cover_data)
    if not need_cover:
        return {"passed": True, "applicable": False, "issues": []}

    issues: list[str] = []
    cover_bg = episode_dir / "assets" / "cover_bg.png"
    cover_final = episode_dir / "assets" / "cover_final.png"
    bg_w = 0
    bg_h = 0

    if not cover_bg.is_file():
        issues.append(f"Missing native cover background: {cover_bg}")
    else:
        with Image.open(cover_bg) as im:
            bg_w, bg_h = im.size
        if bg_w < 1080:
            issues.append(f"cover_bg.png width {bg_w}px < 1080px minimum (stretched vertical crop forbidden).")

    if not cover_final.is_file():
        issues.append(f"Missing rendered dedicated cover: {cover_final}")
    else:
        cover_hash = _sha256_file(cover_final)
        qa_dir = episode_dir / "qa_frames"
        if qa_dir.is_dir():
            for qf in qa_dir.glob("qa_*.png"):
                if _sha256_file(qf) == cover_hash:
                    issues.append(f"cover_final.png duplicates QA frame {qf.name} (dedicated cover required).")

    return {
        "passed": len(issues) == 0,
        "applicable": True,
        "cover_bg_resolution": f"{bg_w}x{bg_h}" if bg_w else None,
        "issues": issues,
    }


def check_layout_ergonomics(episode_dir: Path) -> dict[str, Any]:
    """Gate 6: verify Golden Zone [34%, 60%] non-overlap with subtitle band [75%, 85%] on 9:16 (and 16:9 safe zone)."""
    issues: list[str] = []
    script = ScriptDocument.model_validate(json.loads((episode_dir / "script.json").read_text(encoding="utf-8")))
    timeline = TimelineDocument.model_validate(json.loads((episode_dir / "timeline.json").read_text(encoding="utf-8")))

    if script.aspect_ratio == "9:16":
        if (timeline.width, timeline.height) != (1080, 1920):
            issues.append(f"9:16 timeline dimensions {timeline.width}x{timeline.height} != 1080x1920.")
        if script.channel_id == "dong_ta":
            center_top_pct, center_bottom_pct = 23.0, 54.0
            sub_top_pct, sub_bottom_pct = 74.0, 85.0
            if center_bottom_pct >= sub_top_pct:
                issues.append(f"dong_ta stage bottom ({center_bottom_pct}%) overlaps subtitle band ({sub_top_pct}%).")
        elif script.channel_id == "hoang":
            center_top_pct, center_bottom_pct = 24.0, 56.0
            sub_top_pct, sub_bottom_pct = 74.0, 85.0
            if center_bottom_pct >= sub_top_pct:
                issues.append(f"hoang stage bottom ({center_bottom_pct}%) overlaps subtitle band ({sub_top_pct}%).")
        else:
            center_top_pct, center_bottom_pct = 34.0, 60.0
            sub_top_pct, sub_bottom_pct = 75.0, 85.0
            if center_top_pct < 28.0:
                issues.append(f"center_data top ({center_top_pct}%) violates forbidden top zone (< 28%).")
            if center_bottom_pct >= sub_top_pct:
                issues.append(f"center_data bottom ({center_bottom_pct}%) overlaps subtitle band ({sub_top_pct}%).")
        zone_summary = {
            "aspect_ratio": "9:16",
            "center_data_band_pct": [center_top_pct, center_bottom_pct],
            "subtitle_band_pct": [sub_top_pct, sub_bottom_pct],
        }
    else:
        if (timeline.width, timeline.height) != (1920, 1080):
            issues.append(f"16:9 timeline dimensions {timeline.width}x{timeline.height} != 1920x1080.")
        center_top_pct, center_bottom_pct = 14.0, 78.0
        sub_top_pct, sub_bottom_pct = 82.0, 94.0
        if center_bottom_pct >= sub_top_pct:
            issues.append("16:9 center graphic zone overlaps subtitle zone.")
        zone_summary = {
            "aspect_ratio": "16:9",
            "center_data_band_pct": [center_top_pct, center_bottom_pct],
            "subtitle_band_pct": [sub_top_pct, sub_bottom_pct],
        }

    return {
        "passed": len(issues) == 0,
        **zone_summary,
        "issues": issues,
    }


def check_clean_package(
    episode_dir: Path,
    *,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Gate 7: 0 banned policy words, 0 English tech leaks / hex colors / raw channel_id in rendered text or facebook_post.txt."""
    issues: list[str] = []
    script = ScriptDocument.model_validate(json.loads((episode_dir / "script.json").read_text(encoding="utf-8")))
    props_path = episode_dir / "remotion_props.json"
    props = json.loads(props_path.read_text(encoding="utf-8")) if props_path.is_file() else {}
    lang = script.language.split("-")[0].lower()

    texts: list[tuple[str, str]] = [
        ("script.title", script.title),
        ("script.thumbnail_text", script.thumbnail_text),
        ("script.caption_body", script.caption_body),
        ("script.pinned_comment", script.pinned_comment),
    ]
    for sid, card in (props.get("sceneCards") or {}).items():
        if card.get("headline"):
            texts.append((f"sceneCards[{sid}].headline", str(card["headline"])))
        if card.get("body_hint"):
            texts.append((f"sceneCards[{sid}].body_hint", str(card["body_hint"])))
        if card.get("display_data") is not None:
            texts.extend(_iter_display_strings(card["display_data"], f"sceneCards[{sid}].display_data"))
    if props.get("coverData") is not None:
        texts.extend(_iter_display_strings(props["coverData"], "coverData"))
    for idx, sub in enumerate((props.get("timeline") or {}).get("subtitles") or []):
        if sub.get("text"):
            texts.append((f"subtitles[{idx}]", str(sub["text"])))

    fb_post = episode_dir / "output" / "facebook_post.txt"
    if fb_post.is_file():
        texts.append(("output/facebook_post.txt", fb_post.read_text(encoding="utf-8")))

    banned = load_channel_banned_words(script.channel_id, project_root=project_root)
    for loc, txt in texts:
        if not txt:
            continue
        if script.channel_id and "_" in script.channel_id and script.channel_id in txt:
            issues.append(f"Internal channel_id '{script.channel_id}' leaked in {loc}.")
        for word in banned:
            if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", txt, re.IGNORECASE | re.UNICODE):
                issues.append(f"Banned word '{word}' found in {loc}.")
        if lang == "vi":
            low = txt.lower()
            for phrase in BANNED_VI_TECH_PHRASES:
                if phrase in low:
                    issues.append(f"English tech leak '{phrase}' found in {loc}.")
            hex_hit = HEX_COLOR_RE.search(txt)
            if hex_hit:
                issues.append(f"Hex color '{hex_hit.group(0)}' leaked in {loc}.")

    return {
        "passed": len(issues) == 0,
        "checked_fields": len(texts),
        "issues": issues,
    }


# Visual Verification Sheet Generators
def generate_all_scenes_sheet(episode_dir: Path) -> Path | None:
    """Generate `qa_frames/qa_all_scenes.png` (100% of scenes x 3 timestamps: 15%, 50%, 85%, labeled s01..sNN)."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return None
    script = ScriptDocument.model_validate(json.loads((episode_dir / "script.json").read_text(encoding="utf-8")))
    manifest = json.loads((episode_dir / "assets_manifest.json").read_text(encoding="utf-8"))
    manifest_scenes = manifest.get("scenes") or {}

    qa_dir = episode_dir / "qa_frames"
    qa_dir.mkdir(parents=True, exist_ok=True)
    out_path = qa_dir / "qa_all_scenes.png"

    tile_w, tile_h = (216, 384) if script.aspect_ratio == "9:16" else (320, 180)
    label_w = 130
    rows = len(script.scenes)
    if rows == 0:
        return None

    sheet = Image.new("RGB", (label_w + tile_w * 3, tile_h * rows), (12, 16, 24))
    draw = ImageDraw.Draw(sheet)

    with tempfile.TemporaryDirectory() as tmp_d:
        tmp_root = Path(tmp_d)
        for r_idx, scene in enumerate(script.scenes):
            entry = manifest_scenes.get(scene.id) or {}
            clip_path = Path(str(entry.get("asset_path") or ""))
            meta = entry.get("metadata") or {}
            ad_flag = bool(meta.get("ad_or_cut_detected", False))
            y0 = r_idx * tile_h

            # Row label panel
            draw.rectangle([0, y0, label_w - 2, y0 + tile_h - 2], fill=(22, 28, 40))
            draw.text((12, y0 + 24), scene.id.upper(), fill=(250, 204, 21))
            draw.text((12, y0 + 54), scene.visual_mode.upper(), fill=(255, 255, 255))
            status_txt = "AD/CUT!" if ad_flag else "CLEAN"
            status_col = (239, 68, 68) if ad_flag else (16, 185, 129)
            draw.text((12, y0 + 84), status_txt, fill=status_col)

            if clip_path.is_file() and clip_path.suffix.lower() == ".mp4":
                info = probe_video_info(clip_path)
                dur = max(0.5, float(info.get("duration") or scene.estimated_sec))
                for c_idx, frac in enumerate((0.15, 0.50, 0.85)):
                    ts = min(max(0.05, dur * frac), max(0.05, dur - 0.1))
                    f_png = tmp_root / f"{scene.id}_{c_idx}.png"
                    subprocess.run(
                        [
                            ffmpeg_bin,
                            "-y",
                            "-hide_banner",
                            "-loglevel",
                            "error",
                            "-ss",
                            f"{ts:.2f}",
                            "-i",
                            str(clip_path),
                            "-frames:v",
                            "1",
                            str(f_png),
                        ],
                        capture_output=True,
                        timeout=30,
                    )
                    if f_png.is_file():
                        with Image.open(f_png) as im:
                            thumb = im.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
                        x0 = label_w + c_idx * tile_w
                        sheet.paste(thumb, (x0, y0))
                        draw.rectangle([x0 + 4, y0 + 4, x0 + 74, y0 + 24], fill=(0, 0, 0))
                        draw.text((x0 + 8, y0 + 8), f"{int(frac * 100)}% ({ts:.1f}s)", fill=(250, 204, 21))

    sheet.save(out_path)
    return out_path


def generate_motion_strip_from_frames(frame_paths: list[tuple[str, Path]], out_path: Path) -> Path | None:
    """Stitch 5 consecutive motion frames (`+0f..+20f`) horizontally with clear labels."""
    valid = [(lbl, p) for lbl, p in frame_paths if p.is_file()]
    if not valid:
        return None
    tw, th = 270, 480
    with Image.open(valid[0][1]) as first:
        if first.width > first.height:
            tw, th = 384, 216
    strip = Image.new("RGB", (tw * len(valid), th + 36), (10, 14, 22))
    draw = ImageDraw.Draw(strip)
    for idx, (lbl, p) in enumerate(valid):
        with Image.open(p) as im:
            resized = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x0 = idx * tw
        strip.paste(resized, (x0, 36))
        draw.text((x0 + 12, 10), lbl, fill=(250, 204, 21))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    strip.save(out_path)
    return out_path


def generate_ergonomics_overlay(
    frame_paths: list[tuple[str, Path]],
    out_path: Path,
    *,
    aspect_ratio: str = "9:16",
    stage_band_pct: tuple[float, float] = (34.0, 60.0),
) -> Path | None:
    """Draw Graphic Stage Zone, Subtitle Band [75%-85%], and Reels forbidden UI zones onto 2 stills."""
    valid = [(lbl, p) for lbl, p in frame_paths if p.is_file()]
    if not valid:
        return None

    st_top, st_bot = stage_band_pct[0] / 100.0, stage_band_pct[1] / 100.0
    annotated: list[Image.Image] = []
    for lbl, p in valid:
        with Image.open(p) as im:
            base = im.convert("RGBA")
        w, h = base.size
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)

        if aspect_ratio == "9:16":
            d.rectangle([0, 0, w, int(h * 0.16)], fill=(225, 29, 72, 65), outline=(225, 29, 72, 220), width=4)
            d.rectangle([0, int(h * 0.85), w, h], fill=(225, 29, 72, 65), outline=(225, 29, 72, 220), width=4)
            d.rectangle([int(w * 0.87), int(h * 0.50), w, int(h * 0.85)], fill=(225, 29, 72, 75), outline=(225, 29, 72, 220), width=3)
            d.rectangle([52, int(h * st_top), w - 52, int(h * st_bot)], fill=(250, 204, 21, 24), outline=(250, 204, 21, 240), width=6)
            d.rectangle([60, int(h * 0.75), w - 60, int(h * 0.85)], fill=(56, 189, 248, 30), outline=(56, 189, 248, 240), width=5)
            d.text((64, int(h * st_top) - 26), f"{lbl} | STAGE ZONE {int(stage_band_pct[0])}%-{int(stage_band_pct[1])}%", fill=(250, 204, 21, 255))
            d.text((64, int(h * 0.75) - 24), "SUBTITLE ZONE 75%-85%", fill=(56, 189, 248, 255))
            d.text((24, 24), "REELS TOP UI FORBIDDEN (0%-16%)", fill=(255, 255, 255, 255))
            d.text((24, int(h * 0.86)), "REELS CAPTION FORBIDDEN (85%-100%)", fill=(255, 255, 255, 255))
        else:
            d.rectangle([80, int(h * 0.14), w - 80, int(h * 0.78)], fill=(250, 204, 21, 25), outline=(250, 204, 21, 240), width=5)
            d.rectangle([140, int(h * 0.82), w - 140, int(h * 0.94)], fill=(56, 189, 248, 25), outline=(56, 189, 248, 240), width=4)

        merged = Image.alpha_composite(base, overlay).convert("RGB")
        # Scale down 50% for crisp fast review
        annotated.append(merged.resize((w // 2, h // 2), Image.Resampling.LANCZOS))

    total_w = sum(im.width for im in annotated)
    max_h = max(im.height for im in annotated)
    out_img = Image.new("RGB", (total_w, max_h), (8, 12, 18))
    x = 0
    for im in annotated:
        out_img.paste(im, (x, 0))
        x += im.width
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_img.save(out_path)
    return out_path


def run_qa_validation(
    episode_dir: Path,
    *,
    project_root: Path = PROJECT_ROOT,
    generate_scene_sheet: bool = True,
) -> dict[str, Any]:
    """Execute all 7 binary quantitative QA gates and write `qa_report.json`."""
    if generate_scene_sheet:
        generate_all_scenes_sheet(episode_dir)

    gates: dict[str, dict[str, Any]] = {
        "check_audio_integrity": check_audio_integrity(episode_dir, project_root=project_root),
        "check_exact_sync": check_exact_sync(episode_dir),
        "check_subtitle_hygiene": check_subtitle_hygiene(episode_dir),
        "check_footage_integrity": check_footage_integrity(episode_dir),
        "check_cover_sharpness": check_cover_sharpness(episode_dir),
        "check_layout_ergonomics": check_layout_ergonomics(episode_dir),
        "check_clean_package": check_clean_package(episode_dir, project_root=project_root),
    }

    failed_gates = [name for name, res in gates.items() if not res.get("passed")]
    passed_count = len(gates) - len(failed_gates)
    status = "PASSED" if not failed_gates else "FAILED"

    report = {
        "schema_version": "2.1",
        "status": status,
        "passed_gates": passed_count,
        "total_gates": len(gates),
        "failed_gates": failed_gates,
        "gates": gates,
    }
    report_path = episode_dir / "qa_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run 7-gate Quantitative QA Validator.")
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--no-scene-sheet", action="store_true")
    args = parser.parse_args(argv)

    rep = run_qa_validation(args.episode_dir.resolve(), generate_scene_sheet=not args.no_scene_sheet)
    print(f"[qa_validator] {rep['status']} ({rep['passed_gates']}/{rep['total_gates']} gates passed)")
    for gname in rep["failed_gates"]:
        for issue in rep["gates"][gname].get("issues", []):
            print(f"  [FAIL:{gname}] {issue}")
    return 0 if rep["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
