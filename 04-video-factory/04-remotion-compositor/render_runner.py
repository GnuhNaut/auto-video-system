#!/usr/bin/env python3
"""Stage 4b: Visual QA Frame Capture & Remotion/FFmpeg Render Runner.

Builds timeline.json, captures 4 QA frames (0s, 3s, mid, end) into `qa_frames/`,
and renders `assets/raw_video.mp4` via either:
- `remotion`: serves episode assets & local fonts over a temporary local HTTP server
  (`127.0.0.1:<ephemeral_port>`) so Chromium never blocks `file:///`, then invokes
  `npx remotion still` + `npx remotion render`, closing the server in `finally`.
- `ffmpeg-fallback`: flat Brand-DNA video rendered directly with FFmpeg (ideal for fast CI/pytest).
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import threading
import urllib.parse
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

FONT_EXTENSIONS = {".ttf", ".otf", ".woff2"}


class _ReadOnlyAssetHandler(http.server.BaseHTTPRequestHandler):
    """Minimal read-only HTTP handler serving /assets/<file> and /fonts/<file>."""

    assets_dir: Path
    fonts_dir: Path

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return  # Keep console clean during renders

    def _resolve_target(self) -> Path | None:
        parsed = urllib.parse.urlparse(self.path)
        req_path = urllib.parse.unquote(parsed.path)
        if req_path.startswith("/assets/"):
            rel = req_path[len("/assets/") :]
            base = self.assets_dir.resolve()
        elif req_path.startswith("/fonts/"):
            rel = req_path[len("/fonts/") :]
            base = self.fonts_dir.resolve()
        else:
            return None

        # Reject path traversal or nested segments outside the served root
        if not rel or "/" in rel or "\\" in rel or rel in {".", ".."}:
            return None
        candidate = (base / rel).resolve()
        try:
            candidate.relative_to(base)
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    def do_HEAD(self) -> None:  # noqa: N802
        target = self._resolve_target()
        if not target:
            self.send_error(404, "Not Found")
            return
        ctype, _ = mimetypes.guess_type(str(target))
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(target.stat().st_size))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        target = self._resolve_target()
        if not target:
            self.send_error(404, "Not Found")
            return
        data = target.read_bytes()
        ctype, _ = mimetypes.guess_type(str(target))
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)


class LocalAssetServer:
    """Context-managed daemon ThreadingHTTPServer bound to 127.0.0.1:0."""

    def __init__(self, assets_dir: Path, fonts_dir: Path) -> None:
        self.assets_dir = assets_dir.resolve()
        self.fonts_dir = fonts_dir.resolve()
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.base_url: str = ""

    def start(self) -> str:
        handler_cls = type(
            "BoundAssetHandler",
            (_ReadOnlyAssetHandler,),
            {"assets_dir": self.assets_dir, "fonts_dir": self.fonts_dir},
        )
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        server.daemon_threads = True
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self._server = server
        self._thread = thread
        self.base_url = f"http://127.0.0.1:{port}"
        return self.base_url

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None

    def __enter__(self) -> "LocalAssetServer":
        self.start()
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.stop()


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


def _discover_font_urls(fonts_dir: Path, asset_base_url: str | None) -> list[dict[str, str]]:
    if not asset_base_url or not fonts_dir.is_dir():
        return []
    out: list[dict[str, str]] = []
    for entry in sorted(fonts_dir.iterdir()):
        if entry.is_file() and entry.suffix.lower() in FONT_EXTENSIONS:
            out.append(
                {
                    "family": entry.stem,
                    "url": f"{asset_base_url}/fonts/{urllib.parse.quote(entry.name)}",
                }
            )
    return out


def _write_remotion_props(
    episode_dir: Path,
    timeline_dict: dict[str, Any],
    brand_dna: dict[str, Any],
    *,
    asset_base_url: str | None = None,
    fonts_dir: Path | None = None,
) -> Path:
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
            if asset_base_url and a_path.is_file():
                media_src = f"{asset_base_url}/assets/{urllib.parse.quote(a_path.name)}"
            else:
                media_src = str(a_path)
            scene_cards[scene_id] = {
                "scene_id": scene_id,
                "asset_type": a_type,
                "headline": item.get("metadata", {}).get("headline", ""),
                "body_hint": "",
                "media_src": media_src,
            }

    resolved_fonts = fonts_dir or (PROJECT_ROOT / "_runtime" / "media-library" / "fonts")
    font_urls = _discover_font_urls(resolved_fonts, asset_base_url)

    props_payload: dict[str, Any] = {
        "timeline": timeline_dict,
        "brandDna": brand_dna,
        "sceneCards": scene_cards,
        "fontUrls": font_urls,
    }
    props_path = episode_dir / "remotion_props.json"
    props_path.write_text(
        json.dumps(props_payload, indent=2, ensure_ascii=False) + "\n",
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
        proc = subprocess.run(
            cmd,
            cwd=str(REMOTION_APP_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"remotion still failed on frame {frame_num}: {(proc.stderr or proc.stdout).strip()[:500]}")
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
    proc = subprocess.run(
        render_cmd,
        cwd=str(REMOTION_APP_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"remotion render failed: {(proc.stderr or proc.stdout).strip()[:500]}")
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
    qa_frames = _compute_qa_frames(timeline.total_frames, timeline.fps)
    raw_video = episode_dir / "assets" / "raw_video.mp4"
    fonts_dir = project_root / "_runtime" / "media-library" / "fonts"

    if render_mode == "remotion":
        server = LocalAssetServer(episode_dir / "assets", fonts_dir)
        base_url = server.start()
        try:
            props_path = _write_remotion_props(
                episode_dir,
                timeline_dict,
                brand_dna,
                asset_base_url=base_url,
                fonts_dir=fonts_dir,
            )
            captured = _render_via_remotion(episode_dir, props_path, qa_frames, raw_video)
        finally:
            server.stop()
    elif render_mode == "ffmpeg-fallback":
        props_path = _write_remotion_props(
            episode_dir,
            timeline_dict,
            brand_dna,
            asset_base_url=None,
            fonts_dir=fonts_dir,
        )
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
