#!/usr/bin/env python3
"""Stage 4b: Dedicated Cover, Quantitative QA Gate (FAIL-FAST), Visual Verification Sheets & Remotion Render Runner."""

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

from asset_factory import ensure_football_badges, extract_native_cover_bg, load_brand_dna  # noqa: E402
from models import ScriptDocument  # noqa: E402
from qa_validator import (  # noqa: E402
    generate_all_scenes_sheet,
    generate_ergonomics_overlay,
    generate_motion_strip_from_frames,
    run_qa_validation,
)
from timeline_builder import build_timeline  # noqa: E402

FONT_EXTENSIONS = {".ttf", ".otf", ".woff2"}
BADGE_EXTENSIONS = {".png", ".svg", ".webp"}
MIME_OVERRIDES = {
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".webp": "image/webp",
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
    """Read-only HTTP handler serving /assets/, /fonts/, /badges/, and /branding/ with Range support."""

    assets_dir: Path
    fonts_dir: Path
    badges_dir: Path | None
    branding_dir: Path | None
    players_dir: Path | None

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
        elif req_path.startswith("/badges/") and self.badges_dir is not None:
            rel = req_path[len("/badges/") :]
            base = self.badges_dir.resolve()
        elif req_path.startswith("/branding/") and self.branding_dir is not None:
            rel = req_path[len("/branding/") :]
            base = self.branding_dir.resolve()
        elif req_path.startswith("/players/") and self.players_dir is not None:
            rel = req_path[len("/players/") :]
            base = self.players_dir.resolve()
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
        if ext in MIME_OVERRIDES:
            return MIME_OVERRIDES[ext]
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

    def __init__(
        self,
        assets_dir: Path,
        fonts_dir: Path,
        badges_dir: Path | None = None,
        branding_dir: Path | None = None,
        players_dir: Path | None = None,
    ) -> None:
        self.assets_dir = assets_dir.resolve()
        self.fonts_dir = fonts_dir.resolve()
        self.badges_dir = badges_dir.resolve() if badges_dir is not None else None
        self.branding_dir = branding_dir.resolve() if branding_dir is not None else None
        self.players_dir = players_dir.resolve() if players_dir is not None else None
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.base_url: str = ""

    def start(self) -> str:
        handler_cls = type(
            "BoundAssetHandler",
            (_ReadOnlyAssetHandler,),
            {
                "assets_dir": self.assets_dir,
                "fonts_dir": self.fonts_dir,
                "badges_dir": self.badges_dir,
                "branding_dir": self.branding_dir,
                "players_dir": self.players_dir,
            },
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
    return [
        ("qa_00_start.png", 0),
        ("qa_01_hook_3s.png", min(last_frame, 3 * fps)),
        ("qa_02_mid.png", min(last_frame, total_frames // 2)),
        ("qa_03_end.png", last_frame),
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


def _discover_badge_urls(badges_dir: Path | None, asset_base_url: str | None) -> dict[str, str]:
    if not badges_dir or not badges_dir.is_dir():
        return {}
    out: dict[str, str] = {}
    # Prefer .png over .svg when both exist for the same stem
    entries = sorted(badges_dir.iterdir(), key=lambda p: (0 if p.suffix.lower() == ".png" else 1, p.name))
    for entry in entries:
        if not entry.is_file() or entry.suffix.lower() not in BADGE_EXTENSIONS:
            continue
        url = f"{asset_base_url}/badges/{urllib.parse.quote(entry.name)}" if asset_base_url else str(entry)
        stem = entry.stem.lower()
        out.setdefault(stem, url)
        out[entry.name] = url
    return out


def _derive_cover_data(script_raw: dict[str, Any]) -> dict[str, Any]:
    raw_cd = script_raw.get("cover_data") if isinstance(script_raw.get("cover_data"), dict) else {}
    home_team = str(raw_cd.get("home_team") or "CAHN").strip()
    away_team = str(raw_cd.get("away_team") or "BẮC NINH").strip()
    matchup = str(raw_cd.get("matchup") or f"{home_team} vs {away_team}").strip()
    thumb = str(script_raw.get("thumbnail_text") or raw_cd.get("headline") or "").strip()
    words = thumb.split()
    return {
        "league": str(raw_cd.get("league") or "V-LEAGUE").strip(),
        "matchup": matchup,
        "home_team": home_team,
        "away_team": away_team,
        "home_badge": str(raw_cd.get("home_badge") or "cahn").strip(),
        "away_badge": str(raw_cd.get("away_badge") or "bac_ninh").strip(),
        "home_color": str(raw_cd.get("home_color") or "#E11D48").strip(),
        "away_color": str(raw_cd.get("away_color") or "#F59E0B").strip(),
        "headline": thumb,
        "headline_top": str(raw_cd.get("headline_top") or (" ".join(words[:2]) if len(words) >= 3 else thumb)).strip(),
        "headline_accent": str(raw_cd.get("headline_accent") or (" ".join(words[2:]) if len(words) >= 3 else "")).strip(),
        "subhead": str(raw_cd.get("subhead") or "").strip(),
    }


def _iter_strings(obj: Any, prefix: str = "") -> list[tuple[str, str]]:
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
            }:
                continue
            found.extend(_iter_strings(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(_iter_strings(item, f"{prefix}[{idx}]"))
    return found


def validate_production_qa(episode_dir: Path, props_payload: dict[str, Any]) -> None:
    """Fast pre-render check (backwards-compatible entry point alongside full 7-gate qa_validator.py)."""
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

    if channel_id in {"football_reels_vi", "dong_ta", "hoang"}:
        scenes = timeline.get("scenes") or []
        if not scenes:
            errors.append(f"{channel_id} timeline has 0 scenes.")
        for sc in scenes:
            sid = str(sc.get("scene_id") or "")
            card = scene_cards.get(sid) or {}
            a_type = card.get("asset_type")
            if a_type != "footage":
                errors.append(f"Scene '{sid}' on {channel_id} has asset_type={a_type!r} (must be 'footage').")
                continue
            asset_path = Path(str(sc.get("asset_path") or ""))
            if not asset_path.is_file() or asset_path.suffix.lower() != ".mp4":
                errors.append(f"Scene '{sid}' footage MP4 missing or invalid: {asset_path}")
            elif asset_path.stat().st_size < 1024:
                errors.append(f"Scene '{sid}' footage MP4 is empty/corrupt ({asset_path.stat().st_size} bytes): {asset_path}")

    if errors:
        raise RuntimeError("Production QA Gate FAILED:\n  - " + "\n  - ".join(errors))


def _discover_branding_urls(branding_dir: Path | None, asset_base_url: str | None) -> dict[str, str]:
    if not branding_dir or not branding_dir.is_dir():
        return {}
    out: dict[str, str] = {}
    for entry in sorted(branding_dir.iterdir()):
        if entry.is_file() and entry.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg"}:
            url = f"{asset_base_url}/branding/{urllib.parse.quote(entry.name)}" if asset_base_url else str(entry)
            out[entry.stem.lower()] = url
            out[entry.name] = url
    return out


def _discover_player_urls(players_dir: Path | None, asset_base_url: str | None) -> dict[str, str]:
    if not players_dir or not players_dir.is_dir():
        return {}
    out: dict[str, str] = {}
    for entry in sorted(players_dir.iterdir()):
        if entry.is_file() and entry.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            url = f"{asset_base_url}/players/{urllib.parse.quote(entry.name)}" if asset_base_url else str(entry)
            out[entry.stem.lower()] = url
            out[entry.name] = url
    return out


def _write_remotion_props(
    episode_dir: Path,
    timeline_dict: dict[str, Any],
    brand_dna: dict[str, Any],
    *,
    asset_base_url: str | None = None,
    fonts_dir: Path | None = None,
    badges_dir: Path | None = None,
    branding_dir: Path | None = None,
    players_dir: Path | None = None,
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
        visual_mode = str(sc_raw.get("visual_mode") or "action")
        is_verdict = bool(sc_raw.get("is_verdict", False))

        if a_type == "motion_card" and a_path.is_file():
            card_data = json.loads(a_path.read_text(encoding="utf-8"))
            scene_cards[scene_id] = {
                "scene_id": scene_id,
                "asset_type": "motion_card",
                "visual_mode": visual_mode,
                "is_verdict": is_verdict,
                "headline": headline or str(card_data.get("headline") or ""),
                "body_hint": "",
                "display_data": display_data if display_data is not None else card_data.get("display_data"),
            }
        else:
            media_src = (
                f"{asset_base_url}/assets/{urllib.parse.quote(a_path.name)}"
                if (asset_base_url and a_path.is_file())
                else str(a_path)
            )
            entry: dict[str, Any] = {
                "scene_id": scene_id,
                "asset_type": a_type,
                "visual_mode": visual_mode,
                "is_verdict": is_verdict,
                "headline": headline,
                "body_hint": "",
                "media_src": media_src,
                "display_data": display_data,
            }
            if meta.get("sliced_seconds"):
                entry["clip_seconds"] = float(meta["sliced_seconds"])
            scene_cards[scene_id] = entry

    channel_id = str(script_raw.get("channel_id") or brand_dna.get("channel_id") or "")
    resolved_fonts = fonts_dir or (PROJECT_ROOT / "_runtime" / "media-library" / "fonts")
    resolved_badges = badges_dir or (PROJECT_ROOT / "_runtime" / "media-library" / "badges" / channel_id)
    font_urls = _discover_font_urls(resolved_fonts, asset_base_url)
    badge_urls = _discover_badge_urls(resolved_badges, asset_base_url)

    alignment_words: list[dict[str, Any]] = []
    alignment_path = episode_dir / "alignment.json"
    if alignment_path.is_file():
        align_raw = json.loads(alignment_path.read_text(encoding="utf-8"))
        if isinstance(align_raw, dict) and isinstance(align_raw.get("words"), list):
            alignment_words = align_raw["words"]

    cover_bg = episode_dir / "assets" / "cover_bg.png"
    cover_image_src: str | None = None
    if cover_bg.is_file():
        cover_image_src = (
            f"{asset_base_url}/assets/{urllib.parse.quote(cover_bg.name)}"
            if asset_base_url
            else str(cover_bg)
        )

    branding_urls = _discover_branding_urls(branding_dir, asset_base_url)
    resolved_players = players_dir or (PROJECT_ROOT / "_runtime" / "media-library" / "players" / channel_id)
    player_urls = _discover_player_urls(resolved_players, asset_base_url)

    # Read optional audio_choreography.json (`pivot_sec` -> exact `pivotFrame`)
    pivot_frame: int | None = None
    choreo_path = episode_dir / "audio_choreography.json"
    if choreo_path.is_file():
        try:
            choreo_meta = json.loads(choreo_path.read_text(encoding="utf-8"))
            if choreo_meta.get("pivot_sec") is not None:
                pivot_frame = max(0, int(round(float(choreo_meta["pivot_sec"]) * float(timeline_dict.get("fps") or 30))))
        except Exception:
            pass

    props_payload: dict[str, Any] = {
        "timeline": timeline_dict,
        "brandDna": brand_dna,
        "sceneCards": scene_cards,
        "fontUrls": font_urls,
        "badgeUrls": badge_urls,
        "brandingUrls": branding_urls,
        "playerUrls": player_urls,
        "alignmentWords": alignment_words,
        "thumbnailText": str(script_raw.get("thumbnail_text") or "").strip(),
        "coverData": _derive_cover_data(script_raw),
        "channelPayload": script_raw.get("channel_payload") or {},
    }
    if pivot_frame is not None:
        props_payload["pivotFrame"] = pivot_frame
    if cover_image_src:
        props_payload["coverImageSrc"] = cover_image_src

    props_path = episode_dir / "remotion_props.json"
    props_path.write_text(
        json.dumps(props_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return props_path


def _remotion_still(npx_bin: str, comp_id: str, out_png: Path, frame_num: int, props_path: Path) -> None:
    cmd = [
        npx_bin,
        "remotion",
        "still",
        "src/index.ts",
        comp_id,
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
        raise RuntimeError(f"remotion still {comp_id}@{frame_num} failed: {(proc.stderr or proc.stdout).strip()[:500]}")


def _capture_remotion_qa_and_cover(
    episode_dir: Path,
    props_path: Path,
    props_payload: dict[str, Any],
    qa_frames: list[tuple[str, int]],
    *,
    render_dedicated_cover: bool,
) -> list[str]:
    npx_bin = shutil.which("npx.cmd" if os.name == "nt" else "npx") or shutil.which("npx")
    if not npx_bin:
        raise RuntimeError("npx not found in PATH for Remotion rendering")

    channel_id = str((props_payload.get("brandDna") or {}).get("channel_id") or "")
    cover_comp = (
        "HoangCover"
        if channel_id == "hoang"
        else ("DongTaCover" if channel_id == "dong_ta" else "FootballCover")
    )
    if render_dedicated_cover:
        cover_out = episode_dir / "assets" / "cover_final.png"
        cover_out.parent.mkdir(parents=True, exist_ok=True)
        _remotion_still(npx_bin, cover_comp, cover_out, 0, props_path)

    qa_dir = episode_dir / "qa_frames"
    qa_dir.mkdir(parents=True, exist_ok=True)
    captured: list[str] = []
    for fname, frame_num in qa_frames:
        out_png = qa_dir / fname
        _remotion_still(npx_bin, "AutoVideoMain", out_png, frame_num, props_path)
        captured.append(str(out_png))

    # Capture visual verification sheets: qa_all_scenes.png, qa_motion_strip.png, qa_ergonomics_overlay.png
    generate_all_scenes_sheet(episode_dir)

    tl_scenes = (props_payload.get("timeline") or {}).get("scenes") or []
    scene_cards = props_payload.get("sceneCards") or {}
    total_frames = int((props_payload.get("timeline") or {}).get("total_frames") or 1)
    aspect_ratio = str((props_payload.get("brandDna") or {}).get("aspect_ratio") or "9:16")

    center_scenes = [
        sc for sc in tl_scenes if (scene_cards.get(sc["scene_id"]) or {}).get("visual_mode") == "center_data"
    ]

    with tempfile.TemporaryDirectory() as tmp_d:
        tmp_root = Path(tmp_d)
        if channel_id == "dong_ta" and tl_scenes:
            is_human = str((props_payload.get("channelPayload") or {}).get("style_mode") or "") == "human_editor"
            if is_human:
                freeze_sc = next(
                    (sc for sc in tl_scenes if ((scene_cards.get(sc["scene_id"]) or {}).get("display_data") or {}).get("motion_primitive") == "freeze_annotate"),
                    tl_scenes[min(1, len(tl_scenes) - 1)],
                )
                paper_sc = next(
                    (sc for sc in tl_scenes if ((scene_cards.get(sc["scene_id"]) or {}).get("display_data") or {}).get("motion_primitive") == "paper_stat"),
                    tl_scenes[min(2, len(tl_scenes) - 1)],
                )
                fs = int(freeze_sc["start_frame"])
                ps = int(paper_sc["start_frame"])
                strip_specs = [
                    (f"{freeze_sc['scene_id']} +6f", min(total_frames - 1, fs + 6)),
                    (f"{freeze_sc['scene_id']} +14f", min(total_frames - 1, fs + 14)),
                    (f"{freeze_sc['scene_id']} +24f", min(total_frames - 1, fs + 24)),
                    (f"{paper_sc['scene_id']} +4f", min(total_frames - 1, ps + 4)),
                    (f"{paper_sc['scene_id']} +16f", min(total_frames - 1, ps + 16)),
                ]
                ergo_scenes = [paper_sc, tl_scenes[-1]]
            else:
                piv = int(props_payload.get("pivotFrame") or min(total_frames - 1, 60))
                proof_sc = tl_scenes[2] if len(tl_scenes) >= 3 else tl_scenes[0]
                proof_start = int(proof_sc["start_frame"])
                strip_specs = [
                    (f"pivot-3f ({max(0, piv - 3)})", max(0, piv - 3)),
                    (f"pivot+2f ({min(total_frames - 1, piv + 2)})", min(total_frames - 1, piv + 2)),
                    (f"pivot+7f ({min(total_frames - 1, piv + 7)})", min(total_frames - 1, piv + 7)),
                    (f"{proof_sc['scene_id']} +4f", min(total_frames - 1, proof_start + 4)),
                    (f"{proof_sc['scene_id']} +18f", min(total_frames - 1, proof_start + 18)),
                ]
                ergo_scenes = [tl_scenes[1] if len(tl_scenes) >= 2 else tl_scenes[0], tl_scenes[-1]]

            motion_list: list[tuple[str, Path]] = []
            for idx_m, (lbl, f_idx) in enumerate(strip_specs):
                p = tmp_root / f"m_{idx_m}.png"
                _remotion_still(npx_bin, "AutoVideoMain", p, f_idx, props_path)
                motion_list.append((lbl, p))
            generate_motion_strip_from_frames(motion_list, qa_dir / "qa_motion_strip.png")

            ergo_list: list[tuple[str, Path]] = []
            for sc in ergo_scenes:
                f_idx = min(total_frames - 1, int(sc["start_frame"]) + min(22, max(4, int(sc["duration_frames"]) // 2)))
                p = tmp_root / f"e_{sc['scene_id']}.png"
                _remotion_still(npx_bin, "AutoVideoMain", p, f_idx, props_path)
                ergo_list.append((sc["scene_id"].upper(), p))
            generate_ergonomics_overlay(
                ergo_list,
                qa_dir / "qa_ergonomics_overlay.png",
                aspect_ratio=aspect_ratio,
                stage_band_pct=(23.0, 54.0),
            )
        elif center_scenes:
            first_cd = center_scenes[0]
            base_f = int(first_cd["start_frame"])
            motion_list = []
            for offset in (0, 5, 10, 15, 20):
                f_idx = min(total_frames - 1, base_f + offset)
                p = tmp_root / f"m_{offset}.png"
                _remotion_still(npx_bin, "AutoVideoMain", p, f_idx, props_path)
                motion_list.append((f"{first_cd['scene_id']} +{offset}f", p))
            generate_motion_strip_from_frames(motion_list, qa_dir / "qa_motion_strip.png")

            verdict_cd = next(
                (sc for sc in center_scenes if (scene_cards.get(sc["scene_id"]) or {}).get("is_verdict")),
                center_scenes[-1],
            )
            chosen = [center_scenes[0]]
            if verdict_cd["scene_id"] != center_scenes[0]["scene_id"]:
                chosen.append(verdict_cd)
            elif len(center_scenes) >= 2:
                chosen.append(center_scenes[-1])

            ergo_list = []
            for sc in chosen:
                f_idx = min(total_frames - 1, int(sc["start_frame"]) + min(18, max(2, int(sc["duration_frames"]) // 2)))
                p = tmp_root / f"e_{sc['scene_id']}.png"
                _remotion_still(npx_bin, "AutoVideoMain", p, f_idx, props_path)
                ergo_list.append((sc["scene_id"].upper(), p))
            ergo_stage_band = (24.0, 56.0) if channel_id == "hoang" else (34.0, 60.0)
            generate_ergonomics_overlay(
                ergo_list,
                qa_dir / "qa_ergonomics_overlay.png",
                aspect_ratio=aspect_ratio,
                stage_band_pct=ergo_stage_band,
            )

    return captured


def _render_video_via_remotion(props_path: Path, raw_video: Path) -> None:
    npx_bin = shutil.which("npx.cmd" if os.name == "nt" else "npx") or shutil.which("npx")
    if not npx_bin:
        raise RuntimeError("npx not found in PATH for Remotion rendering")
    raw_video.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [npx_bin, "remotion", "render", "src/index.ts", "AutoVideoMain", str(raw_video), f"--props={props_path}"],
        cwd=str(REMOTION_APP_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"remotion render failed: {(proc.stderr or proc.stdout).strip()[:500]}")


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
                    f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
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
    qa_only: bool = False,
    enforce_qa_gate: bool = True,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Execute Stage 4 (04_remotion): timeline, cover, QA visuals, 7-gate qa_validator FAIL-FAST, then raw_video.mp4."""
    timeline = build_timeline(episode_dir, fps=fps, project_root=project_root)
    timeline_dict = json.loads(timeline.model_dump_json())

    script_data = json.loads((episode_dir / "script.json").read_text(encoding="utf-8"))
    script_obj = ScriptDocument.model_validate(script_data)
    channel_id = script_obj.channel_id
    brand_dna = load_brand_dna(channel_id, project_root=project_root)
    qa_frames = _compute_qa_frames(timeline.total_frames, timeline.fps)
    raw_video = episode_dir / "assets" / "raw_video.mp4"
    fonts_dir = project_root / "_runtime" / "media-library" / "fonts"
    badges_dir = project_root / "_runtime" / "media-library" / "badges" / channel_id
    branding_dir = project_root / "_runtime" / "media-library" / "branding" / channel_id
    players_dir = project_root / "_runtime" / "media-library" / "players" / channel_id

    if channel_id == "football_reels_vi":
        ensure_football_badges(channel_id, project_root=project_root)

    want_dedicated_cover = channel_id in {"football_reels_vi", "dong_ta", "hoang"} or bool(script_obj.cover_data)
    cover_bg = episode_dir / "assets" / "cover_bg.png"
    if want_dedicated_cover and not cover_bg.is_file():
        manifest = json.loads((episode_dir / "assets_manifest.json").read_text(encoding="utf-8"))
        extract_native_cover_bg(episode_dir, script_obj, manifest.get("scenes") or {}, project_root=project_root)

    qa_report: dict[str, Any] | None = None

    if render_mode == "remotion":
        server = LocalAssetServer(episode_dir / "assets", fonts_dir, badges_dir, branding_dir, players_dir)
        base_url = server.start()
        try:
            props_path = _write_remotion_props(
                episode_dir,
                timeline_dict,
                brand_dna,
                asset_base_url=base_url,
                fonts_dir=fonts_dir,
                badges_dir=badges_dir,
                branding_dir=branding_dir,
                players_dir=players_dir,
            )
            props_payload = json.loads(props_path.read_text(encoding="utf-8"))
            validate_production_qa(episode_dir, props_payload)
            captured = _capture_remotion_qa_and_cover(
                episode_dir,
                props_path,
                props_payload,
                qa_frames,
                render_dedicated_cover=want_dedicated_cover,
            )
            # Run deterministic 7-gate QA validator FAIL-FAST BEFORE expensive MP4 render
            qa_report = run_qa_validation(episode_dir, project_root=project_root, generate_scene_sheet=False)
            if enforce_qa_gate and qa_report["status"] != "PASSED":
                details = "; ".join(
                    f"{g}: {', '.join(qa_report['gates'][g].get('issues', []))}" for g in qa_report["failed_gates"]
                )
                raise RuntimeError(f"QA Validator FAILED ({qa_report['passed_gates']}/{qa_report['total_gates']}): {details}")
            if not qa_only:
                _render_video_via_remotion(props_path, raw_video)
        finally:
            server.stop()
    elif render_mode == "ffmpeg-fallback":
        props_path = _write_remotion_props(
            episode_dir,
            timeline_dict,
            brand_dna,
            asset_base_url=None,
            fonts_dir=fonts_dir,
            badges_dir=badges_dir,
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
        qa_report = run_qa_validation(episode_dir, project_root=project_root, generate_scene_sheet=False)
    else:
        raise ValueError(f"Unsupported render_mode '{render_mode}'. Use 'remotion' or 'ffmpeg-fallback'.")

    cover_final = episode_dir / "assets" / "cover_final.png"
    return {
        "timeline_json": str(episode_dir / "timeline.json"),
        "remotion_props_json": str(props_path),
        "raw_video_mp4": str(raw_video) if raw_video.is_file() else None,
        "cover_final_png": str(cover_final) if cover_final.is_file() else None,
        "qa_report_json": str(episode_dir / "qa_report.json"),
        "qa_status": qa_report["status"] if qa_report else None,
        "qa_frames": captured,
        "render_mode": render_mode,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 4 Remotion Compositor & Deterministic QA Gate.")
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--render-mode", choices=["remotion", "ffmpeg-fallback"], default="remotion")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--qa-only", action="store_true", help="Capture cover + QA sheets & run qa_validator without rendering raw_video.mp4")
    args = parser.parse_args(argv)

    res = run_remotion_stage(
        args.episode_dir.resolve(),
        render_mode=args.render_mode,
        fps=args.fps,
        qa_only=args.qa_only,
    )
    print(f"[render_runner] Done ({res['render_mode']}, qa={res['qa_status']}), QA frames: {len(res['qa_frames'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
