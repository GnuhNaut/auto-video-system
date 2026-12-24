#!/usr/bin/env python3
"""Stage 4b: Pre-Render Production QA Gate, Dedicated Cover Still, Visual QA Capture & Remotion Runner.

Builds timeline.json, extracts the sharpest close-up cover background (`assets/cover_bg.png`),
validates strict production QA rules (`validate_production_qa`), renders dedicated cover
(`FootballCover` -> `assets/cover_final.png`), captures 4 QA frames (0s, 3s, mid, end) into
`qa_frames/`, and renders `assets/raw_video.mp4`.
"""

from __future__ import annotations

import argparse
import http.server
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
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
FONT_MIME_MAP = {
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".woff2": "font/woff2",
}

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
    "football_reels_vi",
)
HEX_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


class _ReadOnlyAssetHandler(http.server.BaseHTTPRequestHandler):
    """Minimal read-only HTTP handler serving /assets/<file> and /fonts/<file> with Range support."""

    assets_dir: Path
    fonts_dir: Path

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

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

        if not rel or "/" in rel or "\\" in rel or rel in {".", ".."}:
            return None
        candidate = (base / rel).resolve()
        try:
            candidate.relative_to(base)
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    def _guess_mime(self, target: Path) -> str:
        ext = target.suffix.lower()
        if ext in FONT_MIME_MAP:
            return FONT_MIME_MAP[ext]
        ctype, _ = mimetypes.guess_type(str(target))
        return ctype or "application/octet-stream"

    def do_HEAD(self) -> None:  # noqa: N802
        target = self._resolve_target()
        if not target:
            self.send_error(404, "Not Found")
            return
        self.send_response(200)
        self.send_header("Content-Type", self._guess_mime(target))
        self.send_header("Content-Length", str(target.stat().st_size))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        target = self._resolve_target()
        if not target:
            self.send_error(404, "Not Found")
            return

        file_size = target.stat().st_size
        ctype = self._guess_mime(target)
        range_hdr = self.headers.get("Range")

        if range_hdr and range_hdr.startswith("bytes="):
            spec = range_hdr[len("bytes=") :].split(",")[0].strip()
            parts = spec.split("-", 1)
            try:
                start = int(parts[0]) if parts[0] else 0
                end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
            except ValueError:
                self.send_error(416, "Invalid Range")
                return
            start = max(0, min(start, max(0, file_size - 1)))
            end = max(start, min(end, max(0, file_size - 1)))
            length = (end - start) + 1
            with target.open("rb") as fh:
                fh.seek(start)
                chunk = fh.read(length)
            self.send_response(206)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(len(chunk)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            try:
                self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass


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


def extract_cover_background(
    episode_dir: Path,
    script_raw: dict[str, Any],
    timeline_dict: dict[str, Any],
) -> Path | None:
    """Extract the sharpest close-up frame from episode footage into `assets/cover_bg.png`.

    Lossless PNG byte size at fixed 1080x1920 resolution directly reflects high-frequency spatial
    detail (sharp facial/kit texture scores higher than flat wide-angle turf or motion blur).
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return None

    assets_dir = episode_dir / "assets"
    cover_bg = assets_dir / "cover_bg.png"
    cover_cfg = script_raw.get("cover_data") if isinstance(script_raw.get("cover_data"), dict) else {}

    candidates: list[tuple[Path, float]] = []
    preferred_scene = str(cover_cfg.get("source_scene_id") or "").strip()
    preferred_offset = cover_cfg.get("frame_offset_sec")

    if preferred_scene:
        clip_path = assets_dir / f"{preferred_scene}.mp4"
        if clip_path.is_file():
            if preferred_offset is not None:
                base_t = max(0.0, float(preferred_offset))
                for dt in (-0.15, 0.0, 0.15):
                    candidates.append((clip_path, max(0.05, base_t + dt)))
            else:
                for t in (0.4, 1.0, 1.6, 2.2):
                    candidates.append((clip_path, t))

    if not candidates:
        for sc in (timeline_dict.get("scenes") or [])[:8]:
            ap = Path(str(sc.get("asset_path") or ""))
            if ap.is_file() and ap.suffix.lower() == ".mp4":
                candidates.append((ap, 0.7))
                candidates.append((ap, 1.7))

    if not candidates:
        return None

    best_bytes = -1
    with tempfile.TemporaryDirectory() as tmp_d:
        tmp_root = Path(tmp_d)
        for idx, (clip_path, ts) in enumerate(candidates):
            cand_png = tmp_root / f"cand_{idx}.png"
            proc = subprocess.run(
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
                    str(cand_png),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            if proc.returncode == 0 and cand_png.is_file():
                sz = cand_png.stat().st_size
                if sz > best_bytes:
                    best_bytes = sz
                    cover_bg.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cand_png, cover_bg)

    return cover_bg if cover_bg.is_file() and cover_bg.stat().st_size > 1024 else None


def _derive_cover_data(script_raw: dict[str, Any]) -> dict[str, str]:
    raw_cd = script_raw.get("cover_data") if isinstance(script_raw.get("cover_data"), dict) else {}
    league = str(raw_cd.get("league") or "V-LEAGUE").strip()
    matchup = str(raw_cd.get("matchup") or "").strip()
    subhead = str(raw_cd.get("subhead") or "").strip()
    headline = str(script_raw.get("thumbnail_text") or raw_cd.get("headline") or "").strip()

    scenes = script_raw.get("scenes") or []
    first_dd = scenes[0].get("display_data") if scenes and isinstance(scenes[0], dict) else {}
    if not isinstance(first_dd, dict):
        first_dd = {}

    if not matchup:
        home = str(first_dd.get("home_team") or "").strip()
        away = str(first_dd.get("away_team") or "").strip()
        if home and away:
            matchup = f"{home} vs {away}"
        else:
            title_head = str(script_raw.get("title") or "").split(":", 1)[0].strip()
            matchup = title_head or "TÂM ĐIỂM V-LEAGUE"

    if not subhead:
        badge = str(first_dd.get("badge") or (scenes[0].get("on_screen_text") if scenes else "") or "").strip()
        words = badge.split()
        subhead = " ".join(words[:5]) if words else ""

    return {
        "league": league,
        "matchup": matchup,
        "headline": headline,
        "subhead": subhead,
    }


def _iter_strings(obj: Any, prefix: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(obj, str):
        found.append((prefix, obj))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in {"card_type", "highlight", "accent", "source_scene_id"}:
                continue
            found.extend(_iter_strings(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(_iter_strings(item, f"{prefix}[{idx}]"))
    return found


def validate_production_qa(
    episode_dir: Path,
    props_payload: dict[str, Any],
) -> None:
    """Hard pre-render Production QA Gate."""
    brand_dna = props_payload.get("brandDna") or {}
    timeline = props_payload.get("timeline") or {}
    scene_cards = props_payload.get("sceneCards") or {}

    channel_id = str(brand_dna.get("channel_id") or "")
    language = str(brand_dna.get("language") or "").lower()
    script_path = episode_dir / "script.json"
    if script_path.is_file():
        try:
            sc_meta = json.loads(script_path.read_text(encoding="utf-8"))
            if sc_meta.get("channel_id"):
                channel_id = str(sc_meta["channel_id"])
            if sc_meta.get("language"):
                language = str(sc_meta["language"]).lower()
        except Exception:
            pass
    errors: list[str] = []

    if language.startswith("vi"):
        texts_to_check: list[tuple[str, str]] = []
        for sid, card in scene_cards.items():
            if card.get("headline"):
                texts_to_check.append((f"sceneCards[{sid}].headline", str(card["headline"])))
            if card.get("body_hint"):
                texts_to_check.append((f"sceneCards[{sid}].body_hint", str(card["body_hint"])))
            if card.get("display_data") is not None:
                texts_to_check.extend(_iter_strings(card["display_data"], f"sceneCards[{sid}].display_data"))
        if props_payload.get("coverData") is not None:
            texts_to_check.extend(_iter_strings(props_payload["coverData"], "coverData"))
        for idx, sub in enumerate(timeline.get("subtitles") or []):
            if sub.get("text"):
                texts_to_check.append((f"subtitles[{idx}].text", str(sub["text"])))

        for loc, text in texts_to_check:
            lower = text.lower()
            for phrase in BANNED_VI_TECH_PHRASES:
                if phrase in lower:
                    errors.append(f"English/internal tech leak '{phrase}' found in {loc}: {text!r}")
            hex_hit = HEX_COLOR_RE.search(text)
            if hex_hit:
                errors.append(f"Raw hex color '{hex_hit.group(0)}' found in {loc}: {text!r}")

    if channel_id == "football_reels_vi":
        scenes = timeline.get("scenes") or []
        if not scenes:
            errors.append("football_reels_vi timeline has 0 scenes.")
        for sc in scenes:
            sid = str(sc.get("scene_id") or "")
            card = scene_cards.get(sid) or {}
            a_type = card.get("asset_type")
            if a_type != "footage":
                errors.append(f"Scene '{sid}' on football_reels_vi has asset_type={a_type!r} (must be 'footage').")
                continue
            asset_path = Path(str(sc.get("asset_path") or ""))
            if not asset_path.is_file() or asset_path.suffix.lower() != ".mp4":
                errors.append(f"Scene '{sid}' footage MP4 missing or invalid: {asset_path}")
            elif asset_path.stat().st_size < 1024:
                errors.append(f"Scene '{sid}' footage MP4 is empty/corrupt ({asset_path.stat().st_size} bytes): {asset_path}")

    if errors:
        raise RuntimeError("Production QA Gate FAILED:\n  - " + "\n  - ".join(errors))


def _write_remotion_props(
    episode_dir: Path,
    timeline_dict: dict[str, Any],
    brand_dna: dict[str, Any],
    *,
    asset_base_url: str | None = None,
    fonts_dir: Path | None = None,
) -> Path:
    manifest = json.loads((episode_dir / "assets_manifest.json").read_text(encoding="utf-8"))
    script_raw: dict[str, Any] = {}
    script_scenes_by_id: dict[str, dict[str, Any]] = {}
    script_path = episode_dir / "script.json"
    if script_path.is_file():
        script_raw = json.loads(script_path.read_text(encoding="utf-8"))
        for s in script_raw.get("scenes") or []:
            if isinstance(s, dict) and s.get("id"):
                script_scenes_by_id[str(s["id"])] = s

    scene_cards: dict[str, Any] = {}
    for scene_id, item in manifest.get("scenes", {}).items():
        a_type = item.get("asset_type", "motion_card")
        a_path = Path(item.get("asset_path", ""))
        sc_raw = script_scenes_by_id.get(scene_id, {})
        meta = item.get("metadata") or {}
        headline = str(sc_raw.get("on_screen_text") or meta.get("headline") or "").strip()
        display_data = sc_raw.get("display_data") if sc_raw.get("display_data") is not None else meta.get("display_data")

        if a_type == "motion_card" and a_path.is_file():
            card_data = json.loads(a_path.read_text(encoding="utf-8"))
            scene_cards[scene_id] = {
                "scene_id": scene_id,
                "asset_type": "motion_card",
                "headline": headline or str(card_data.get("headline") or ""),
                "body_hint": "",
                "display_data": display_data if display_data is not None else card_data.get("display_data"),
            }
        else:
            if asset_base_url and a_path.is_file():
                media_src = f"{asset_base_url}/assets/{urllib.parse.quote(a_path.name)}"
            else:
                media_src = str(a_path)
            entry: dict[str, Any] = {
                "scene_id": scene_id,
                "asset_type": a_type,
                "headline": headline,
                "body_hint": "",
                "media_src": media_src,
                "display_data": display_data,
            }
            if meta.get("sliced_seconds"):
                entry["clip_seconds"] = float(meta["sliced_seconds"])
            scene_cards[scene_id] = entry

    resolved_fonts = fonts_dir or (PROJECT_ROOT / "_runtime" / "media-library" / "fonts")
    font_urls = _discover_font_urls(resolved_fonts, asset_base_url)

    alignment_words: list[dict[str, Any]] = []
    alignment_path = episode_dir / "alignment.json"
    if alignment_path.is_file():
        align_raw = json.loads(alignment_path.read_text(encoding="utf-8"))
        if isinstance(align_raw, dict) and isinstance(align_raw.get("words"), list):
            alignment_words = align_raw["words"]

    channel_id = str(script_raw.get("channel_id") or brand_dna.get("channel_id") or "")
    cover_bg = episode_dir / "assets" / "cover_bg.png"
    if channel_id == "football_reels_vi" and not cover_bg.is_file():
        extract_cover_background(episode_dir, script_raw, timeline_dict)

    cover_image_src: str | None = None
    if cover_bg.is_file():
        cover_image_src = (
            f"{asset_base_url}/assets/{urllib.parse.quote(cover_bg.name)}"
            if asset_base_url
            else str(cover_bg)
        )

    props_payload: dict[str, Any] = {
        "timeline": timeline_dict,
        "brandDna": brand_dna,
        "sceneCards": scene_cards,
        "fontUrls": font_urls,
        "alignmentWords": alignment_words,
        "thumbnailText": str(script_raw.get("thumbnail_text") or "").strip(),
        "coverData": _derive_cover_data(script_raw),
    }
    if cover_image_src:
        props_payload["coverImageSrc"] = cover_image_src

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
    *,
    render_dedicated_cover: bool = False,
) -> list[str]:
    npx_bin = shutil.which("npx.cmd" if os.name == "nt" else "npx") or shutil.which("npx")
    if not npx_bin:
        raise RuntimeError("npx not found in PATH for Remotion rendering")

    if render_dedicated_cover:
        cover_out = episode_dir / "assets" / "cover_final.png"
        cover_out.parent.mkdir(parents=True, exist_ok=True)
        cover_cmd = [
            npx_bin,
            "remotion",
            "still",
            "src/index.ts",
            "FootballCover",
            str(cover_out),
            "--frame=0",
            f"--props={props_path}",
        ]
        c_proc = subprocess.run(
            cover_cmd,
            cwd=str(REMOTION_APP_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
        )
        if c_proc.returncode != 0:
            raise RuntimeError(f"remotion still FootballCover failed: {(c_proc.stderr or c_proc.stdout).strip()[:500]}")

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
    *,
    render_dedicated_cover: bool = False,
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

    if render_dedicated_cover:
        cover_bg = episode_dir / "assets" / "cover_bg.png"
        cover_final = episode_dir / "assets" / "cover_final.png"
        if cover_bg.is_file():
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-hide_banner",
                    "-i",
                    str(cover_bg),
                    "-vf",
                    f"drawbox=x=0:y={int(height * 0.52)}:w={width}:h=16:color=0x{accent_hex}:t=fill",
                    "-frames:v",
                    "1",
                    str(cover_final),
                ],
                capture_output=True,
                timeout=30,
            )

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
    """Execute Stage 4 (04_remotion): timeline, cover_bg, QA gate, FootballCover, 4 QA frames, raw_video.mp4."""
    timeline = build_timeline(episode_dir, fps=fps, project_root=project_root)
    timeline_dict = json.loads(timeline.model_dump_json())

    script_data = json.loads((episode_dir / "script.json").read_text(encoding="utf-8"))
    channel_id = str(script_data.get("channel_id") or "")
    brand_dna = load_brand_dna(channel_id, project_root=project_root)
    qa_frames = _compute_qa_frames(timeline.total_frames, timeline.fps)
    raw_video = episode_dir / "assets" / "raw_video.mp4"
    fonts_dir = project_root / "_runtime" / "media-library" / "fonts"

    want_dedicated_cover = channel_id == "football_reels_vi"
    if want_dedicated_cover:
        extract_cover_background(episode_dir, script_data, timeline_dict)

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
            props_payload = json.loads(props_path.read_text(encoding="utf-8"))
            validate_production_qa(episode_dir, props_payload)
            captured = _render_via_remotion(
                episode_dir,
                props_path,
                qa_frames,
                raw_video,
                render_dedicated_cover=want_dedicated_cover,
            )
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
        props_payload = json.loads(props_path.read_text(encoding="utf-8"))
        validate_production_qa(episode_dir, props_payload)
        captured = _render_via_ffmpeg_fallback(
            episode_dir,
            timeline_dict,
            brand_dna,
            qa_frames,
            raw_video,
            render_dedicated_cover=want_dedicated_cover,
        )
    else:
        raise ValueError(f"Unsupported render_mode '{render_mode}'. Use 'remotion' or 'ffmpeg-fallback'.")

    cover_final = episode_dir / "assets" / "cover_final.png"
    return {
        "timeline_json": str(episode_dir / "timeline.json"),
        "remotion_props_json": str(props_path),
        "raw_video_mp4": str(raw_video),
        "cover_final_png": str(cover_final) if cover_final.is_file() else None,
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
