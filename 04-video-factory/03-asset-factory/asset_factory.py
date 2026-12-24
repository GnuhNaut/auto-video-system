#!/usr/bin/env python3
"""Stage 3: Asset Factory for auto-video-system.

Reads script.json + channels/<channel_id>/brand-dna.json and routes each scene's
visual_cue to one of three zero-cost asset pipelines:
- `motion_card` (default): flat JSON spec for Remotion React motion graphics
  (NEVER leaks `visual_cue` into on-screen `body_hint`)
- `comfyui:<prompt>`: local ComfyUI API (or pure-stdlib flat brand-DNA PNG in mock mode)
- `footage:<local_path|youtube_url|ytsearch:query>[|start=<sec>][|duration=<sec>]`:
  downloads remote clips via yt-dlp into `_runtime/tmp/`, caches originals under
  `_runtime/media-library/footage/<channel_id>/`, slices 4-6s with FFmpeg center-crop
  9:16 + 1.15x zoom (`scale=1242:2208:force_original_aspect_ratio=increase,crop=1080:1920`),
  strips original audio (`-an`) and metadata (`-map_metadata -1`).

Outputs `assets_manifest.json` mapping scene_id -> asset_type, asset_path, metadata.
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

from engine_discovery import get_env  # noqa: E402
from models import ScriptDocument  # noqa: E402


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
    """Write a valid flat PNG using Python stdlib only (bg color + subtle editorial accent band)."""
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


def _probe_video_duration(video_path: Path) -> float | None:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin or not video_path.is_file():
        return None
    proc = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    if proc.returncode != 0:
        return None
    try:
        val = float((proc.stdout or "").strip())
        return val if val > 0 else None
    except ValueError:
        return None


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
    """Download a YouTube URL or `ytsearch:` query via yt-dlp into `_runtime/tmp/`,
    cache the clean MP4 under `_runtime/media-library/footage/<channel_id>/`, and clean up tmp.
    """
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
        "bestvideo[height<=1080][ext=mp4]/best[height<=1080][ext=mp4]/bestvideo[height<=1080]/best[height<=1080]",
        "--remux-video",
        "mp4",
        "-o",
        tmp_template,
        target_query,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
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


def _slice_footage_clip(
    raw_spec: str,
    output_mp4: Path,
    *,
    clip_seconds: float,
    aspect_ratio: str = "9:16",
    channel_id: str = "_template",
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Resolve local/YouTube/ytsearch footage, slice 4-6s, crop 9:16 with 1.15x center zoom, strip audio & metadata."""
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

    target_dur = float(override_dur if override_dur is not None else clip_seconds)
    duration = max(3.0, min(6.0, target_dur))

    src_dur = _probe_video_duration(local_source)
    effective_start = start_sec
    if src_dur is not None:
        if src_dur <= duration:
            effective_start = 0.0
            duration = max(1.0, src_dur)
        elif effective_start + duration > src_dur:
            effective_start = max(0.0, src_dur - duration - 0.25)

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd: list[str] = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-ss",
        f"{effective_start:.2f}",
        "-i",
        str(local_source),
        "-t",
        f"{duration:.2f}",
    ]
    if aspect_ratio == "9:16":
        # 1.24x zoom (1340x2382) + vertical shift dropping ~6% extra top margin to strip TV corner logos & top scorebugs
        cmd.extend(
            [
                "-vf",
                "scale=1340:2382:force_original_aspect_ratio=increase,crop=1080:1920:(in_w-1080)/2:(in_h-1920)*0.62,fps=30",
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
            "21",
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

    return {
        "source": source,
        "cached_source": str(local_source),
        "start_sec": round(effective_start, 2),
        "sliced_seconds": round(duration, 2),
        "cropped_9_16_zoom_115": aspect_ratio == "9:16",
        "audio_stripped": True,
        "metadata_stripped": True,
    }


def run_asset_factory(
    episode_dir: Path,
    *,
    asset_mode: str = "auto",
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Build all visual assets for an episode and write assets_manifest.json."""
    script_path = episode_dir / "script.json"
    script = ScriptDocument.model_validate(json.loads(script_path.read_text(encoding="utf-8")))
    brand_dna = load_brand_dna(script.channel_id, project_root=project_root)

    width, height = (1080, 1920) if script.aspect_ratio == "9:16" else (1920, 1080)
    assets_dir = episode_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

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
                clip_seconds=scene.estimated_sec,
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
            # Default: motion_card flat JSON spec (NEVER copies visual_cue into on-screen body_hint)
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

    manifest = {
        "schema_version": "1.0",
        "episode_id": script.episode_id,
        "channel_id": script.channel_id,
        "aspect_ratio": script.aspect_ratio,
        "scenes": manifest_items,
    }
    manifest_path = episode_dir / "assets_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "assets_manifest_json": str(manifest_path),
        "scene_count": len(manifest_items),
        "scenes": manifest_items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 3 Asset Factory.")
    parser.add_argument("--episode-dir", type=Path, required=True, help="Episode directory")
    parser.add_argument("--asset-mode", choices=["auto", "mock"], default="auto")
    args = parser.parse_args(argv)

    res = run_asset_factory(args.episode_dir.resolve(), asset_mode=args.asset_mode)
    print(f"[asset_factory] Prepared {res['scene_count']} scene asset(s) -> {res['assets_manifest_json']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
