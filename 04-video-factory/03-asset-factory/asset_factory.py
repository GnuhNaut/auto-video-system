#!/usr/bin/env python3
"""Stage 3: Asset Factory v2.1 for auto-video-system.

- High-res yt-dlp downloads (`>=1440p` preferred, fallback `1080p`), cached in `_runtime/media-library/footage/<channel_id>/`
- Native 1.0x center-crop 16:9 -> 9:16 with Lanczos scaling + subtle unsharp + `-g 15` CRF 18 (zero blur, zero Frame-0 stall)
- Clip duration automatically `max(scene_duration + 1.5, 6.0)` read from `alignment.json` / `timeline.json`
- Internal ad/cut detection via FFmpeg `select='gt(scene,0.42)',showinfo` (`detect_internal_cuts`) with smart offset retry
- Club crest badge resolver (`_runtime/media-library/badges/<channel_id>/`) with transparent SVG/PNG shields
- Native 16:9 cover background extractor (`assets/cover_bg.png`, width >= 1280px) directly from original HD source
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.parse
import zlib
from pathlib import Path
from typing import Any

import httpx

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
AUDIO_DIR = PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync"

for p in (str(SCHEMAS_DIR), str(AUDIO_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from aligner import tokenize_script_text  # noqa: E402
from engine_discovery import get_env  # noqa: E402
from models import AlignmentDocument, ScriptDocument  # noqa: E402

PTS_TIME_RE = re.compile(r"pts_time:(\d+(?:\.\d+)?)")


def load_brand_dna(channel_id: str, project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    channels_dir = project_root / "01-skills-and-governance" / "channels"
    candidate = channels_dir / channel_id / "brand-dna.json"
    if not candidate.is_file():
        candidate = channels_dir / "_template" / "brand-dna.json"
    return json.loads(candidate.read_text(encoding="utf-8"))


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int] = (18, 20, 23)) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        return fallback
    try:
        return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)
    except ValueError:
        return fallback


def write_flat_brand_png(
    output_png: Path,
    *,
    width: int = 640,
    height: int = 360,
    bg_hex: str = "#121417",
    accent_hex: str = "#E85D2A",
) -> Path:
    """Write a valid flat PNG using Python stdlib only."""
    output_png.parent.mkdir(parents=True, exist_ok=True)
    bg_rgb = _hex_to_rgb(bg_hex)
    acc_rgb = _hex_to_rgb(accent_hex, (232, 93, 42))

    bg_row = b"\x00" + bytes(bg_rgb) * width
    acc_row = b"\x00" + bytes(acc_rgb) * width
    band_top = int(height * 0.88)
    band_bottom = int(height * 0.91)

    raw_rows = bytearray()
    for y in range(height):
        raw_rows.extend(acc_row if band_top <= y < band_bottom else bg_row)

    def _chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", idat)
        + _chunk(b"IEND", b"")
    )
    output_png.write_bytes(png_bytes)
    return output_png


def ensure_football_badges(
    channel_id: str = "football_reels_vi",
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Path]:
    """Ensure crisp transparent club crest badges exist in `_runtime/media-library/badges/<channel_id>/`.

    Preserves any existing transparent `.png` logos placed in the badges folder and generates
    clean vector `.svg` crests matching official club kit colors for any missing badges.
    """
    badges_dir = project_root / "_runtime" / "media-library" / "badges" / channel_id
    badges_dir.mkdir(parents=True, exist_ok=True)

    svg_specs: dict[str, str] = {
        "cahn": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 144">'
            '<path d="M64 6 L118 24 V74 C118 106 94 128 64 138 C34 128 10 106 10 74 V24 Z" '
            'fill="#C8102E" stroke="#FACC15" stroke-width="6"/>'
            '<path d="M64 16 L108 31 V73 C108 99 88 118 64 127 C40 118 20 99 20 73 V31 Z" '
            'fill="none" stroke="rgba(255,255,255,0.35)" stroke-width="2"/>'
            '<polygon points="64,28 69,43 85,43 72,52 77,67 64,58 51,67 56,52 43,43 59,43" fill="#FACC15"/>'
            '<text x="64" y="99" text-anchor="middle" font-family="Arial, sans-serif" font-weight="900" '
            'font-size="25" fill="#FFFFFF" letter-spacing="1">CAHN</text>'
            '<text x="64" y="116" text-anchor="middle" font-family="Arial, sans-serif" font-weight="700" '
            'font-size="10" fill="#FACC15" letter-spacing="1.5">HÀ NỘI</text>'
            "</svg>"
        ),
        "bac_ninh": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 144">'
            '<path d="M64 6 L118 24 V74 C118 106 94 128 64 138 C34 128 10 106 10 74 V24 Z" '
            'fill="#0F172A" stroke="#F59E0B" stroke-width="6"/>'
            '<path d="M64 12 L112 28 V62 H16 V28 Z" fill="#F59E0B"/>'
            '<text x="64" y="50" text-anchor="middle" font-family="Arial, sans-serif" font-weight="900" '
            'font-size="16" fill="#0F172A" letter-spacing="1">BẮC NINH</text>'
            '<text x="64" y="96" text-anchor="middle" font-family="Arial, sans-serif" font-weight="900" '
            'font-size="30" fill="#F59E0B" letter-spacing="1">BNFC</text>'
            '<circle cx="64" cy="116" r="5" fill="#FFFFFF"/>'
            "</svg>"
        ),
        "nam_dinh": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 144">'
            '<path d="M64 6 L118 24 V74 C118 106 94 128 64 138 C34 128 10 106 10 74 V24 Z" '
            'fill="#1D4ED8" stroke="#FFFFFF" stroke-width="6"/>'
            '<path d="M18 52 H110 V76 H18 Z" fill="#FFFFFF"/>'
            '<text x="64" y="42" text-anchor="middle" font-family="Arial, sans-serif" font-weight="800" '
            'font-size="13" fill="#FFFFFF" letter-spacing="1">THÉP XANH</text>'
            '<text x="64" y="71" text-anchor="middle" font-family="Arial, sans-serif" font-weight="900" '
            'font-size="22" fill="#1D4ED8" letter-spacing="1">TXNĐ</text>'
            '<text x="64" y="106" text-anchor="middle" font-family="Arial, sans-serif" font-weight="800" '
            'font-size="13" fill="#FACC15" letter-spacing="1">NAM ĐỊNH</text>'
            "</svg>"
        ),
        "vleague": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 144">'
            '<path d="M64 6 L118 24 V74 C118 106 94 128 64 138 C34 128 10 106 10 74 V24 Z" '
            'fill="#991B1B" stroke="#FACC15" stroke-width="6"/>'
            '<text x="64" y="76" text-anchor="middle" font-family="Arial, sans-serif" font-weight="900" '
            'font-size="42" fill="#FACC15">V1</text>'
            '<text x="64" y="106" text-anchor="middle" font-family="Arial, sans-serif" font-weight="800" '
            'font-size="12" fill="#FFFFFF" letter-spacing="1.2">V-LEAGUE</text>'
            "</svg>"
        ),
    }

    resolved: dict[str, Path] = {}
    for key, svg_content in svg_specs.items():
        png_cand = badges_dir / f"{key}.png"
        if png_cand.is_file() and png_cand.stat().st_size > 200:
            resolved[key] = png_cand
            continue
        svg_path = badges_dir / f"{key}.svg"
        if not svg_path.is_file():
            svg_path.write_text(svg_content, encoding="utf-8")
        resolved[key] = svg_path
    return resolved


def _generate_comfyui_image(
    prompt_text: str,
    output_png: Path,
    *,
    width: int,
    height: int,
    brand_dna: dict[str, Any],
    asset_mode: str = "auto",
) -> dict[str, Any]:
    palette = brand_dna.get("color_palette", {})
    if asset_mode == "mock":
        write_flat_brand_png(
            output_png,
            width=min(width, 640),
            height=min(height, 640),
            bg_hex=str(palette.get("background", "#121417")),
            accent_hex=str(palette.get("accent", "#E85D2A")),
        )
        return {"generator": "mock_flat_brand_png", "prompt": prompt_text}

    comfy_url = get_env("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
    workflow = {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": abs(hash(prompt_text)) % (2**31),
                "steps": 20,
                "cfg": 7.0,
                "sampler_name": "euler",
                "scheduler": "normal",
                "denoise": 1.0,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt_text, "clip": ["4", 1]}},
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": "neon purple cyan gradient, plastic 3d skin, blurry, watermark, text", "clip": ["4", 1]},
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": output_png.stem, "images": ["8", 0]}},
    }

    with httpx.Client(timeout=60.0) as client:
        resp = client.post(f"{comfy_url}/prompt", json={"prompt": workflow})
        resp.raise_for_status()
        prompt_id = resp.json()["prompt_id"]

        deadline = time.time() + 180.0
        img_info: dict[str, Any] | None = None
        while time.time() < deadline:
            hist = client.get(f"{comfy_url}/history/{prompt_id}")
            hist.raise_for_status()
            data = hist.json()
            if prompt_id in data:
                outputs = data[prompt_id].get("outputs", {})
                for node_out in outputs.values():
                    imgs = node_out.get("images") or []
                    if imgs:
                        img_info = imgs[0]
                        break
                if img_info:
                    break
            time.sleep(1.5)

        if not img_info:
            raise RuntimeError(f"ComfyUI prompt {prompt_id} timed out without image output")

        qs = urllib.parse.urlencode(
            {
                "filename": img_info["filename"],
                "subfolder": img_info.get("subfolder", ""),
                "type": img_info.get("type", "output"),
            }
        )
        img_resp = client.get(f"{comfy_url}/view?{qs}")
        img_resp.raise_for_status()
        output_png.parent.mkdir(parents=True, exist_ok=True)
        output_png.write_bytes(img_resp.content)

    return {"generator": "comfyui", "comfyui_url": comfy_url, "prompt": prompt_text}


def _find_ytdlp() -> str:
    found = shutil.which("yt-dlp")
    if found:
        return found
    for fallback in (
        Path(r"D:\Workspace\yt-dlp\yt-dlp.exe"),
        Path(r"C:\Users\Administrator\AppData\Local\Programs\Python\Python311\Scripts\yt-dlp.exe"),
    ):
        if fallback.is_file():
            return str(fallback)
    raise RuntimeError("yt-dlp executable not found in PATH or known local paths")


def probe_video_info(video_path: Path) -> dict[str, Any]:
    """Probe duration, width, and height via ffprobe."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin or not video_path.is_file():
        return {"duration": None, "width": None, "height": None}
    proc = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "format=duration:stream=width,height",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    if proc.returncode != 0:
        return {"duration": None, "width": None, "height": None}
    try:
        data = json.loads(proc.stdout)
        dur_raw = (data.get("format") or {}).get("duration")
        stream = (data.get("streams") or [{}])[0]
        return {
            "duration": float(dur_raw) if dur_raw is not None else None,
            "width": int(stream["width"]) if "width" in stream else None,
            "height": int(stream["height"]) if "height" in stream else None,
        }
    except Exception:
        return {"duration": None, "width": None, "height": None}


def detect_internal_cuts(
    video_path: Path,
    *,
    threshold: float = 0.42,
    ignore_edge_sec: float = 0.20,
) -> dict[str, Any]:
    """Detect abrupt internal scene cuts or injected ad banners via FFmpeg `select='gt(scene,0.42)',showinfo`."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH for internal cut detection")
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    info = probe_video_info(video_path)
    dur = float(info.get("duration") or 0.0)

    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-hide_banner",
            "-i",
            str(video_path),
            "-vf",
            f"select='gt(scene,{threshold:.2f})',showinfo",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    stderr = proc.stderr or ""
    raw_times = [round(float(m), 3) for m in PTS_TIME_RE.findall(stderr)]
    internal_cuts = [
        t for t in raw_times
        if t > ignore_edge_sec and (dur <= 0.0 or t < dur - ignore_edge_sec)
    ]
    return {
        "ad_or_cut_detected": len(internal_cuts) > 0,
        "cut_timestamps": internal_cuts,
        "cut_count": len(internal_cuts),
        "threshold": threshold,
    }


def parse_footage_spec(raw_spec: str) -> tuple[str, float, float | None]:
    """Parse `<source>[|start=<sec>][|duration=<sec>]` safely (preserving Windows drive colons)."""
    parts = [p.strip() for p in raw_spec.split("|") if p.strip()]
    if not parts:
        raise ValueError("Empty footage specification")
    source = parts[0]
    start_sec = 0.0
    duration_sec: float | None = None
    for kv in parts[1:]:
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        key = k.strip().lower()
        val = v.strip()
        if key == "start":
            start_sec = max(0.0, float(val))
        elif key in {"dur", "duration"}:
            duration_sec = max(1.0, float(val))
    return source, start_sec, duration_sec


def _extract_youtube_id(url: str) -> str | None:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if "youtu.be" in host:
        vid = parsed.path.strip("/").split("/")[0]
        return vid if vid else None
    if "youtube.com" in host:
        qs = urllib.parse.parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            return qs["v"][0]
        m = re.search(r"/(?:shorts|live|embed)/([A-Za-z0-9_-]{6,})", parsed.path)
        if m:
            return m.group(1)
    return None


def _clean_cache_stem(source: str) -> str:
    yt_id = _extract_youtube_id(source)
    if yt_id:
        return f"yt_{re.sub(r'[^A-Za-z0-9_-]', '', yt_id)}"
    digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:10]
    slug = re.sub(r"[^a-z0-9]+", "_", source.lower()).strip("_")[:36] or "clip"
    return f"clip_{slug}_{digest}"


def _download_or_get_cached_footage(
    source: str,
    *,
    channel_id: str,
    project_root: Path = PROJECT_ROOT,
) -> Path:
    """Download a YouTube URL or `ytsearch:` query at highest HD/1440p+ resolution into cache."""
    cache_dir = project_root / "_runtime" / "media-library" / "footage" / channel_id
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = project_root / "_runtime" / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    stem = _clean_cache_stem(source)
    cached_mp4 = cache_dir / f"{stem}.mp4"
    if cached_mp4.is_file() and cached_mp4.stat().st_size > 10_000:
        return cached_mp4

    ytdlp_bin = _find_ytdlp()
    target_query = source
    if target_query.lower().startswith("ytsearch:") and not re.match(r"^ytsearch\d+:", target_query, re.I):
        target_query = "ytsearch1:" + target_query.split(":", 1)[1].strip()

    tmp_prefix = f"dl_{stem}_{int(time.time() * 1000)}"
    tmp_template = str(tmp_dir / f"{tmp_prefix}.%(ext)s")

    cmd = [
        ytdlp_bin,
        "--no-playlist",
        "--no-warnings",
        "-f",
        "bestvideo[height>=1440]+bestaudio/bestvideo[height>=1080]+bestaudio/best[height>=1080]/best",
        "--merge-output-format",
        "mp4",
        "-o",
        tmp_template,
        target_query,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=360)
        if proc.returncode != 0:
            raise RuntimeError(
                f"yt-dlp failed for '{source}' (rc={proc.returncode}): {(proc.stderr or proc.stdout).strip()[:400]}"
            )
        candidates = sorted(
            [p for p in tmp_dir.glob(f"{tmp_prefix}.*") if p.is_file() and p.suffix.lower() in {".mp4", ".mkv", ".webm"}],
            key=lambda p: p.stat().st_size,
            reverse=True,
        )
        if not candidates:
            raise FileNotFoundError(f"yt-dlp succeeded but produced no video file for '{source}'")
        downloaded = candidates[0]
        if downloaded.suffix.lower() != ".mp4":
            ffmpeg_bin = shutil.which("ffmpeg")
            if not ffmpeg_bin:
                raise RuntimeError("ffmpeg required to remux downloaded footage to mp4")
            remux_cmd = [
                ffmpeg_bin,
                "-y",
                "-hide_banner",
                "-i",
                str(downloaded),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-map_metadata",
                "-1",
                str(cached_mp4),
            ]
            rp = subprocess.run(remux_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
            if rp.returncode != 0:
                raise RuntimeError(f"FFmpeg remux failed: {(rp.stderr or rp.stdout).strip()[:300]}")
        else:
            shutil.move(str(downloaded), str(cached_mp4))
    finally:
        for leftover in tmp_dir.glob(f"{tmp_prefix}.*"):
            try:
                leftover.unlink(missing_ok=True)
            except OSError:
                pass

    return cached_mp4


def _run_ffmpeg_slice(
    ffmpeg_bin: str,
    local_source: Path,
    output_mp4: Path,
    *,
    start_sec: float,
    duration: float,
    aspect_ratio: str,
) -> None:
    cmd: list[str] = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-ss",
        f"{start_sec:.2f}",
        "-i",
        str(local_source),
        "-t",
        f"{duration:.2f}",
    ]
    if aspect_ratio == "9:16":
        # 1.0x native-sharp lanczos crop (no pixel-destroying 1.24x zoom) + subtle unsharp
        cmd.extend(
            [
                "-vf",
                "scale=-2:1920:flags=lanczos,crop=1080:1920:(in_w-1080)/2:0,unsharp=5:5:0.55:3:3:0.0,fps=30",
            ]
        )
    cmd.extend(
        [
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-g",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            str(output_mp4),
        ]
    )
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg footage slice failed: {(proc.stderr or proc.stdout).strip()[:400]}")


def _slice_footage_clip(
    raw_spec: str,
    output_mp4: Path,
    *,
    scene_duration: float,
    aspect_ratio: str = "9:16",
    channel_id: str = "_template",
    project_root: Path = PROJECT_ROOT,
    auto_retry_on_cut: bool = True,
) -> dict[str, Any]:
    """Resolve local/YouTube/ytsearch footage, slice `max(scene_duration + 1.5, 6.0)`, check internal cuts."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH for footage slicing")

    source, start_sec, override_dur = parse_footage_spec(raw_spec)
    source_lower = source.lower()
    is_remote = source_lower.startswith(("http://", "https://", "ytsearch"))

    if is_remote:
        local_source = _download_or_get_cached_footage(source, channel_id=channel_id, project_root=project_root)
    else:
        local_source = Path(source)
        if not local_source.is_file():
            alt = (project_root / source).resolve()
            if alt.is_file():
                local_source = alt
        if not local_source.is_file():
            raise FileNotFoundError(f"Local footage file not found: {source}")

    # Guarantee clip length >= max(scene_duration + 1.5, 6.0) when source allows (zero Looping needed!)
    min_needed = max(float(scene_duration) + 1.5, 6.0)
    target_dur = max(min_needed, float(override_dur)) if override_dur is not None else min_needed

    src_info = probe_video_info(local_source)
    src_dur = src_info.get("duration")
    duration = target_dur
    effective_start = start_sec
    if src_dur is not None:
        if src_dur <= duration:
            effective_start = 0.0
            duration = max(1.0, src_dur)
        elif effective_start + duration > src_dur:
            effective_start = max(0.0, src_dur - duration - 0.25)

    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Slice and verify zero internal ad/cut transitions; auto-shift offset if a cut is detected
    candidate_offsets = [0.0]
    if auto_retry_on_cut and src_dur is not None and src_dur > duration + 6.0:
        candidate_offsets.extend([2.0, 4.5, -2.0, 7.0])

    best_cut_res: dict[str, Any] = {"ad_or_cut_detected": False, "cut_timestamps": [], "cut_count": 0}
    chosen_start = effective_start
    for delta in candidate_offsets:
        try_start = max(0.0, effective_start + delta)
        if src_dur is not None and try_start + duration > src_dur:
            continue
        _run_ffmpeg_slice(
            ffmpeg_bin,
            local_source,
            output_mp4,
            start_sec=try_start,
            duration=duration,
            aspect_ratio=aspect_ratio,
        )
        cut_res = detect_internal_cuts(output_mp4)
        chosen_start = try_start
        best_cut_res = cut_res
        if not cut_res["ad_or_cut_detected"]:
            break

    out_info = probe_video_info(output_mp4)
    return {
        "source": source,
        "cached_source": str(local_source),
        "start_sec": round(chosen_start, 2),
        "sliced_seconds": round(float(out_info.get("duration") or duration), 2),
        "width": out_info.get("width"),
        "height": out_info.get("height"),
        "native_1x_lanczos": aspect_ratio == "9:16",
        "ad_or_cut_detected": bool(best_cut_res["ad_or_cut_detected"]),
        "cut_timestamps": best_cut_res["cut_timestamps"],
        "audio_stripped": True,
        "metadata_stripped": True,
    }


def extract_native_cover_bg(
    episode_dir: Path,
    script: ScriptDocument,
    manifest_scenes: dict[str, dict[str, Any]],
    *,
    project_root: Path = PROJECT_ROOT,
) -> Path | None:
    """Extract a native 16:9 high-resolution (>= 1280px wide) still into `assets/cover_bg.png`.

    Reads directly from the uncropped HD 16:9 source video (never upscaling a vertically cropped clip).
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return None

    cover_cfg = script.cover_data if isinstance(script.cover_data, dict) else {}
    cover_bg = episode_dir / "assets" / "cover_bg.png"

    source_video: Path | None = None
    source_ts: float = 0.5

    raw_src_video = str(cover_cfg.get("source_video") or "").strip()
    if raw_src_video:
        if raw_src_video.lower().startswith(("http://", "https://", "ytsearch")):
            source_video = _download_or_get_cached_footage(
                raw_src_video,
                channel_id=script.channel_id,
                project_root=project_root,
            )
        else:
            cand = Path(raw_src_video)
            source_video = cand if cand.is_file() else (project_root / raw_src_video).resolve()
        source_ts = max(0.0, float(cover_cfg.get("source_time_sec", 5.0)))
    else:
        scene_id = str(cover_cfg.get("source_scene_id") or "").strip()
        if not scene_id and script.scenes:
            scene_id = script.scenes[0].id
        entry = manifest_scenes.get(scene_id) or {}
        meta = entry.get("metadata") or {}
        cached_str = str(meta.get("cached_source") or "").strip()
        if cached_str and Path(cached_str).is_file():
            source_video = Path(cached_str)
            base_start = float(meta.get("start_sec") or 0.0)
            offset = float(cover_cfg.get("frame_offset_sec", 0.5))
            source_ts = max(0.0, base_start + offset)
        elif entry.get("asset_path") and Path(str(entry["asset_path"])).suffix.lower() == ".mp4":
            source_video = Path(str(entry["asset_path"]))
            source_ts = max(0.0, float(cover_cfg.get("frame_offset_sec", 0.5)))

    if not source_video or not source_video.is_file():
        return None

    cover_bg.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{source_ts:.2f}",
        "-i",
        str(source_video),
        "-vf",
        "unsharp=5:5:0.45:3:3:0.0",
        "-frames:v",
        "1",
        str(cover_bg),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    if proc.returncode != 0 or not cover_bg.is_file():
        return None
    return cover_bg


def _estimate_scene_durations_from_alignment(
    episode_dir: Path,
    script: ScriptDocument,
) -> dict[str, float]:
    """Read exact per-scene durations from `alignment.json` (or `timeline.json`) before slicing clips."""
    out = {s.id: float(s.estimated_sec) for s in script.scenes}
    align_path = episode_dir / "alignment.json"
    if not align_path.is_file():
        return out
    try:
        alignment = AlignmentDocument.model_validate(json.loads(align_path.read_text(encoding="utf-8")))
        counts = [max(1, len(tokenize_script_text(s.text))) for s in script.scenes]
        total_w = len(alignment.words)
        exact = sum(counts) == total_w
        cursor = 0
        starts: list[float] = []
        for idx, s in enumerate(script.scenes):
            c = counts[idx] if exact else max(1, round((counts[idx] / max(1, sum(counts))) * total_w))
            end_idx = total_w if idx == len(script.scenes) - 1 else min(total_w, cursor + c)
            sl = alignment.words[cursor:end_idx] or [alignment.words[min(cursor, total_w - 1)]]
            starts.append(0.0 if idx == 0 else float(sl[0].start))
            cursor = min(total_w - 1, end_idx)
        for idx, s in enumerate(script.scenes):
            end_t = float(alignment.duration_sec) if idx == len(script.scenes) - 1 else starts[idx + 1]
            out[s.id] = max(1.0, round(end_t - starts[idx], 2))
    except Exception:
        pass
    return out


def run_asset_factory(
    episode_dir: Path,
    *,
    asset_mode: str = "auto",
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Build all visual assets, club badges, and native 16:9 cover background for an episode."""
    script_path = episode_dir / "script.json"
    script = ScriptDocument.model_validate(json.loads(script_path.read_text(encoding="utf-8")))
    brand_dna = load_brand_dna(script.channel_id, project_root=project_root)

    if script.channel_id == "football_reels_vi":
        ensure_football_badges(script.channel_id, project_root=project_root)

    width, height = (1080, 1920) if script.aspect_ratio == "9:16" else (1920, 1080)
    assets_dir = episode_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    scene_durs = _estimate_scene_durations_from_alignment(episode_dir, script)

    manifest_items: dict[str, dict[str, Any]] = {}
    palette = brand_dna.get("color_palette", {})
    typography = brand_dna.get("typography", {})

    for scene in script.scenes:
        cue = scene.visual_cue.strip()
        cue_lower = cue.lower()
        headline = (scene.on_screen_text or "").strip()

        if cue_lower.startswith("comfyui:"):
            prompt = cue.split(":", 1)[1].strip()
            out_png = assets_dir / f"{scene.id}.png"
            meta = _generate_comfyui_image(
                prompt,
                out_png,
                width=width,
                height=height,
                brand_dna=brand_dna,
                asset_mode=asset_mode,
            )
            meta["headline"] = headline
            if scene.display_data is not None:
                meta["display_data"] = scene.display_data
            manifest_items[scene.id] = {
                "scene_id": scene.id,
                "asset_type": "image",
                "asset_path": str(out_png),
                "metadata": meta,
            }
        elif cue_lower.startswith("footage:"):
            raw_spec = cue.split(":", 1)[1].strip()
            out_mp4 = assets_dir / f"{scene.id}.mp4"
            meta = _slice_footage_clip(
                raw_spec,
                out_mp4,
                scene_duration=scene_durs.get(scene.id, scene.estimated_sec),
                aspect_ratio=script.aspect_ratio,
                channel_id=script.channel_id,
                project_root=project_root,
            )
            meta["headline"] = headline
            if scene.display_data is not None:
                meta["display_data"] = scene.display_data
            manifest_items[scene.id] = {
                "scene_id": scene.id,
                "asset_type": "footage",
                "asset_path": str(out_mp4),
                "metadata": meta,
            }
        else:
            card_path = assets_dir / f"{scene.id}_card.json"
            card_payload = {
                "scene_id": scene.id,
                "headline": headline,
                "body_hint": "",
                "display_data": scene.display_data,
                "spoken_text": scene.text,
                "palette": {
                    "background": palette.get("background", "#121417"),
                    "surface": palette.get("surface", "#1C2026"),
                    "primary_text": palette.get("primary_text", "#F5F2EB"),
                    "secondary_text": palette.get("secondary_text", "#A6ADB8"),
                    "accent": palette.get("accent", "#E85D2A"),
                },
                "typography": typography,
            }
            card_path.write_text(json.dumps(card_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            manifest_items[scene.id] = {
                "scene_id": scene.id,
                "asset_type": "motion_card",
                "asset_path": str(card_path),
                "metadata": {
                    "headline": headline,
                    "display_data": scene.display_data,
                },
            }

    # Extract native 16:9 high-res cover_bg.png directly from original uncropped footage
    cover_bg_path: Path | None = None
    if script.channel_id == "football_reels_vi" or script.cover_data:
        cover_bg_path = extract_native_cover_bg(
            episode_dir,
            script,
            manifest_items,
            project_root=project_root,
        )

    manifest = {
        "schema_version": "2.1",
        "episode_id": script.episode_id,
        "channel_id": script.channel_id,
        "aspect_ratio": script.aspect_ratio,
        "cover_bg_path": str(cover_bg_path) if cover_bg_path else None,
        "scenes": manifest_items,
    }
    manifest_path = episode_dir / "assets_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "assets_manifest_json": str(manifest_path),
        "cover_bg_png": str(cover_bg_path) if cover_bg_path else None,
        "scene_count": len(manifest_items),
        "scenes": manifest_items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 3 Asset Factory v2.1.")
    parser.add_argument("--episode-dir", type=Path, required=True, help="Episode directory")
    parser.add_argument("--asset-mode", choices=["auto", "mock"], default="auto")
    args = parser.parse_args(argv)

    res = run_asset_factory(args.episode_dir.resolve(), asset_mode=args.asset_mode)
    print(f"[asset_factory] Prepared {res['scene_count']} scene asset(s) -> {res['assets_manifest_json']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
