#!/usr/bin/env python3
"""Stage 3: Asset Factory for auto-video-system.

Reads script.json + channels/<channel_id>/brand-dna.json and routes each scene's
visual_cue to one of three zero-cost asset pipelines:
- `motion_card` (default): flat JSON spec for Remotion React motion graphics
- `comfyui:<prompt>`: local ComfyUI API (or pure-stdlib flat brand-DNA PNG in mock mode)
- `footage:<path_or_url>`: FFmpeg 3-5s clip slice with original audio stripped (-an)

Outputs `assets_manifest.json` mapping scene_id -> asset_type, asset_path, metadata.
"""

from __future__ import annotations

import argparse
import json
import os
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
    # Minimal standard ComfyUI API workflow graph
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


def _slice_footage_clip(
    source_spec: str,
    output_mp4: Path,
    *,
    clip_seconds: float,
) -> dict[str, Any]:
    """Slice a 3-5s video clip and strip all original audio (-an) via FFmpeg."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH for footage slicing")

    duration = max(3.0, min(5.0, float(clip_seconds)))
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-i",
        source_spec,
        "-t",
        f"{duration:.2f}",
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-map_metadata",
        "-1",
        str(output_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg footage slice failed: {(proc.stderr or proc.stdout).strip()[:400]}")

    return {"source": source_spec, "sliced_seconds": duration, "audio_stripped": True}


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
            manifest_items[scene.id] = {
                "scene_id": scene.id,
                "asset_type": "image",
                "asset_path": str(out_png),
                "metadata": meta,
            }
        elif cue_lower.startswith("footage:"):
            source_spec = cue.split(":", 1)[1].strip()
            out_mp4 = assets_dir / f"{scene.id}.mp4"
            meta = _slice_footage_clip(source_spec, out_mp4, clip_seconds=scene.estimated_sec)
            manifest_items[scene.id] = {
                "scene_id": scene.id,
                "asset_type": "footage",
                "asset_path": str(out_mp4),
                "metadata": meta,
            }
        else:
            # Default: motion_card flat JSON spec for Remotion React rendering
            card_hint = cue.split(":", 1)[1].strip() if cue_lower.startswith("motion_card:") else cue
            card_path = assets_dir / f"{scene.id}_card.json"
            card_payload = {
                "scene_id": scene.id,
                "headline": scene.on_screen_text or card_hint[:48],
                "body_hint": card_hint,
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
                "metadata": {"headline": card_payload["headline"]},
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
