#!/usr/bin/env python3
"""Stage 4b: Visual QA Frame Capture & Remotion/FFmpeg Render Runner.

Builds timeline.json, captures 4 QA frames (0s, 3s, mid, end) into `qa_frames/`,
and renders `assets/raw_video.mp4` via either:
- `remotion`: `npx remotion still` + `npx remotion render`
- `ffmpeg-fallback`: flat Brand-DNA video rendered directly with FFmpeg (ideal for fast CI/pytest)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
REMOTION_APP_DIR = HERE / "remotion-app"
ASSET_DIR = PROJECT_ROOT / "04-video-factory" / "03-asset-factory"

for p in (str(HERE), str(ASSET_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from asset_factory import load_brand_dna  # noqa: E402
from timeline_builder import build_timeline  # noqa: E402


def _compute_qa_frames(total_frames: int, fps: int) -> list[tuple[str, int]]:
    last_frame = max(0, total_frames - 1)
    f_start = 0
    f_3s = min(last_frame, 3 * fps)
    f_mid = min(last_frame, total_frames // 2)
    f_end = last_frame
    return [
        ("qa_00_start.png", f_start),
        ("qa_01_hook_3s.png", f_3s),
        ("qa_02_mid.png", f_mid),
        ("qa_03_end.png", f_end),
    ]


def _write_remotion_props(episode_dir: Path, timeline_dict: dict[str, Any], brand_dna: dict[str, Any]) -> Path:
    manifest = json.loads((episode_dir / "assets_manifest.json").read_text(encoding="utf-8"))
    scene_cards: dict[str, Any] = {}
    for scene_id, item in manifest.get("scenes", {}).items():
        a_type = item.get("asset_type", "motion_card")
        a_path = Path(item.get("asset_path", ""))
        if a_type == "motion_card" and a_path.is_file():
            card_data = json.loads(a_path.read_text(encoding="utf-8"))
            scene_cards[scene_id] = {
                "scene_id": scene_id,
                "asset_type": "motion_card",
                "headline": card_data.get("headline", scene_id),
                "body_hint": card_data.get("body_hint", ""),
            }
        else:
            scene_cards[scene_id] = {
                "scene_id": scene_id,
                "asset_type": a_type,
                "headline": item.get("metadata", {}).get("headline", ""),
                "body_hint": "",
                "media_src": a_path.resolve().as_uri() if a_path.is_file() else str(a_path),
            }

    props_path = episode_dir / "remotion_props.json"
    props_path.write_text(
        json.dumps({"timeline": timeline_dict, "brandDna": brand_dna, "sceneCards": scene_cards}, indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    return props_path


def _render_via_remotion(
    episode_dir: Path,
    props_path: Path,
    qa_frames: list[tuple[str, int]],
    raw_video: Path,
) -> list[str]:
    npx_bin = shutil.which("npx.cmd" if os.name == "nt" else "npx") or shutil.which("npx")
    if not npx_bin:
        raise RuntimeError("npx not found in PATH for Remotion rendering")

    qa_dir = episode_dir / "qa_frames"
    qa_dir.mkdir(parents=True, exist_ok=True)
    captured: list[str] = []

    for fname, frame_num in qa_frames:
        out_png = qa_dir / fname
        cmd = [
            npx_bin,
            "remotion",
            "still",
            "src/index.ts",
            "AutoVideoMain",
            str(out_png),
            f"--frame={frame_num}",
            f"--props={props_path}",
        ]
        proc = subprocess.run(cmd, cwd=str(REMOTION_APP_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        if proc.returncode != 0:
            raise RuntimeError(f"remotion still failed on frame {frame_num}: {(proc.stderr or proc.stdout).strip()[:400]}")
        captured.append(str(out_png))

    raw_video.parent.mkdir(parents=True, exist_ok=True)
    render_cmd = [
        npx_bin,
        "remotion",
        "render",
        "src/index.ts",
        "AutoVideoMain",
        str(raw_video),
        f"--props={props_path}",
    ]
    proc = subprocess.run(render_cmd, cwd=str(REMOTION_APP_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(f"remotion render failed: {(proc.stderr or proc.stdout).strip()[:400]}")
    return captured


def _render_via_ffmpeg_fallback(
    episode_dir: Path,
    timeline_dict: dict[str, Any],
    brand_dna: dict[str, Any],
    qa_frames: list[tuple[str, int]],
    raw_video: Path,
) -> list[str]:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH for ffmpeg-fallback rendering")

    width = int(timeline_dict["width"])
    height = int(timeline_dict["height"])
    fps = int(timeline_dict["fps"])
    total_frames = int(timeline_dict["total_frames"])
    duration_sec = max(0.5, total_frames / float(fps))

    palette = brand_dna.get("color_palette", {})
    bg_hex = str(palette.get("background", "#121417")).lstrip("#")
    accent_hex = str(palette.get("accent", "#E85D2A")).lstrip("#")

    raw_video.parent.mkdir(parents=True, exist_ok=True)
    # Render crisp flat Brand-DNA canvas with an editorial accent bar at the bottom safe zone
    bar_h = max(8, int(height * 0.01))
    bar_y = int(height * 0.88)
    vf = f"drawbox=x=0:y={bar_y}:w={width}:h={bar_h}:color=0x{accent_hex}:t=fill"
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-f",
        "lavfi",
        "-i",
        f"color=c=0x{bg_hex}:s={width}x{height}:r={fps}:d={duration_sec:.3f}",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-map_metadata",
        "-1",
        str(raw_video),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg fallback video render failed: {(proc.stderr or proc.stdout).strip()[:400]}")

    qa_dir = episode_dir / "qa_frames"
    qa_dir.mkdir(parents=True, exist_ok=True)
    captured: list[str] = []
    for fname, frame_num in qa_frames:
        ts = min(max(0.0, duration_sec - 0.05), frame_num / float(fps))
        out_png = qa_dir / fname
        still_cmd = [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-ss",
            f"{ts:.3f}",
            "-i",
            str(raw_video),
            "-frames:v",
            "1",
            str(out_png),
        ]
        sp = subprocess.run(still_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        if sp.returncode != 0:
            raise RuntimeError(f"FFmpeg QA still capture failed for {fname}: {(sp.stderr or sp.stdout).strip()[:300]}")
        captured.append(str(out_png))

    return captured


def run_remotion_stage(
    episode_dir: Path,
    *,
    render_mode: str = "remotion",
    fps: int = 30,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Execute Stage 4 (04_remotion): build timeline.json, capture 4 QA frames, render raw_video.mp4."""
    timeline = build_timeline(episode_dir, fps=fps, project_root=project_root)
    timeline_dict = json.loads(timeline.model_dump_json())

    script_data = json.loads((episode_dir / "script.json").read_text(encoding="utf-8"))
    brand_dna = load_brand_dna(str(script_data["channel_id"]), project_root=project_root)
    props_path = _write_remotion_props(episode_dir, timeline_dict, brand_dna)

    qa_frames = _compute_qa_frames(timeline.total_frames, timeline.fps)
    raw_video = episode_dir / "assets" / "raw_video.mp4"

    if render_mode == "remotion":
        captured = _render_via_remotion(episode_dir, props_path, qa_frames, raw_video)
    elif render_mode == "ffmpeg-fallback":
        captured = _render_via_ffmpeg_fallback(episode_dir, timeline_dict, brand_dna, qa_frames, raw_video)
    else:
        raise ValueError(f"Unsupported render_mode '{render_mode}'. Use 'remotion' or 'ffmpeg-fallback'.")

    return {
        "timeline_json": str(episode_dir / "timeline.json"),
        "remotion_props_json": str(props_path),
        "raw_video_mp4": str(raw_video),
        "qa_frames": captured,
        "render_mode": render_mode,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 4 Remotion Compositor & Visual QA capture.")
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--render-mode", choices=["remotion", "ffmpeg-fallback"], default="remotion")
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args(argv)

    res = run_remotion_stage(args.episode_dir.resolve(), render_mode=args.render_mode, fps=args.fps)
    print(f"[render_runner] Rendered {res['raw_video_mp4']} ({res['render_mode']}), QA frames: {len(res['qa_frames'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
