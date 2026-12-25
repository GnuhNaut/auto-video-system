#!/usr/bin/env python3
"""Stage 4a: Timeline Builder — Exact Token-Cursor Scene Sync & Punctuation-First Subtitles.

Merges `script.json`, `alignment.json`, `assets_manifest.json`, `audio-profile.json`, and
`brand-dna.json` into validated `timeline.json` with 0.00s audio-visual drift.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
AUDIO_DIR = PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync"
ASSET_DIR = PROJECT_ROOT / "04-video-factory" / "03-asset-factory"

for p in (str(SCHEMAS_DIR), str(AUDIO_DIR), str(ASSET_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from aligner import chunk_words_punctuation_first, tokenize_script_text  # noqa: E402
from asset_factory import load_brand_dna  # noqa: E402
from audio_processor import ensure_sports_pulse_bgm, load_audio_profile  # noqa: E402
from models import (  # noqa: E402
    AlignmentDocument,
    ScriptDocument,
    TimelineDocument,
    TimelineSceneTrack,
    TimelineSfxEvent,
    TimelineSubtitleTrack,
)


def _resolve_channel_bgm(channel_id: str, project_root: Path = PROJECT_ROOT) -> str | None:
    profile = load_audio_profile(channel_id, project_root=project_root)
    bgm_dir = project_root / "_runtime" / "media-library" / "bgm"
    bgm_file = str(profile.get("bgm_file") or "").strip()
    if bgm_file and (bgm_dir / bgm_file).is_file():
        return str((bgm_dir / bgm_file).resolve())

    bgm_mode = str(profile.get("bgm_mode") or "ambient").strip().lower()
    if bgm_mode == "sports_pulse":
        return str(ensure_sports_pulse_bgm(project_root).resolve())

    if not bgm_dir.is_dir():
        return None
    # Prefer ambient tracks for non-sports channels
    for ext in ("*.wav", "*.mp3", "*.m4a", "*.ogg"):
        found = [p for p in sorted(bgm_dir.glob(ext)) if "sports_pulse" not in p.name.lower()]
        if found:
            return str(found[0].resolve())
    for ext in ("*.mp3", "*.wav", "*.m4a", "*.ogg"):
        found = sorted(bgm_dir.glob(ext))
        if found:
            return str(found[0].resolve())
    return None


def _resolve_sfx_tag(sfx_tag: str, project_root: Path = PROJECT_ROOT) -> str:
    sfx_dir = project_root / "_runtime" / "media-library" / "sfx"
    if sfx_dir.is_dir():
        for ext in (".wav", ".mp3", ".ogg"):
            candidate = sfx_dir / f"{sfx_tag}{ext}"
            if candidate.is_file():
                return str(candidate.resolve())
    return sfx_tag


def compute_exact_scene_spans(
    script: ScriptDocument,
    alignment: AlignmentDocument,
) -> list[dict[str, Any]]:
    """Exact Token-Cursor Scene Sync: map each scene's tokenized text directly onto `alignment.words`."""
    total_words = len(alignment.words)
    scene_token_counts = [max(1, len(tokenize_script_text(s.text))) for s in script.scenes]
    exact_match = sum(scene_token_counts) == total_words

    spans: list[dict[str, Any]] = []
    cursor = 0
    for idx, scene in enumerate(script.scenes):
        count = (
            scene_token_counts[idx]
            if exact_match
            else max(1, round((scene_token_counts[idx] / max(1, sum(scene_token_counts))) * total_words))
        )
        if idx == len(script.scenes) - 1:
            end_idx = total_words
        else:
            end_idx = min(total_words, cursor + count)
        word_slice = alignment.words[cursor:end_idx] or [alignment.words[min(cursor, total_words - 1)]]
        first_start = float(word_slice[0].start)
        last_end = float(word_slice[-1].end)
        spans.append(
            {
                "scene_id": scene.id,
                "word_start_idx": cursor,
                "word_end_idx": end_idx,
                "first_word_start": first_start,
                "last_word_end": last_end,
                "exact_token_match": exact_match,
            }
        )
        cursor = min(total_words - 1, end_idx)

    # Assign contiguous playback boundaries so scene idx starts on its exact first_word_start (0.00s drift)
    for idx, sp in enumerate(spans):
        sp["start_sec"] = 0.0 if idx == 0 else sp["first_word_start"]
        if idx == len(spans) - 1:
            sp["end_sec"] = float(alignment.duration_sec)
        else:
            sp["end_sec"] = max(sp["last_word_end"], spans[idx + 1]["first_word_start"])
    return spans


def build_timeline(
    episode_dir: Path,
    *,
    fps: int = 30,
    words_per_subtitle: int = 6,
    project_root: Path = PROJECT_ROOT,
) -> TimelineDocument:
    """Build and validate timeline.json from Stage 1-3 episode artifacts with exact token-cursor sync."""
    script = ScriptDocument.model_validate(
        json.loads((episode_dir / "script.json").read_text(encoding="utf-8"))
    )
    alignment = AlignmentDocument.model_validate(
        json.loads((episode_dir / "alignment.json").read_text(encoding="utf-8"))
    )
    manifest_path = episode_dir / "assets_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {"scenes": {}}
    _ = load_brand_dna(script.channel_id, project_root=project_root)

    width, height = (1080, 1920) if script.aspect_ratio == "9:16" else (1920, 1080)
    total_frames = max(fps, int(math.ceil(alignment.duration_sec * fps)))

    voice_clean = episode_dir / "assets" / "voice_clean.wav"
    audio_path = str(voice_clean.resolve() if voice_clean.is_file() else voice_clean)
    bgm_path = _resolve_channel_bgm(script.channel_id, project_root)

    exact_spans = compute_exact_scene_spans(script, alignment)
    scene_tracks: list[TimelineSceneTrack] = []
    sfx_events: list[TimelineSfxEvent] = []
    manifest_scenes: dict[str, Any] = manifest.get("scenes", {})

    num_scenes = len(script.scenes)
    # Compute exact start_frame per scene from exact token-cursor spans (zero overlap, zero gap)
    start_frames: list[int] = [0]
    for idx in range(1, num_scenes):
        sf = int(round(exact_spans[idx]["start_sec"] * fps))
        # Ensure monotonic progression leaving at least 1 frame per scene
        sf = max(start_frames[-1] + 1, min(total_frames - (num_scenes - idx), sf))
        start_frames.append(sf)

    for idx, scene in enumerate(script.scenes):
        sf = start_frames[idx]
        ef = total_frames if idx == num_scenes - 1 else start_frames[idx + 1]
        duration_frames = max(1, ef - sf)
        asset_entry = manifest_scenes.get(scene.id, {})
        asset_path = str(asset_entry.get("asset_path") or (episode_dir / "assets" / f"{scene.id}_card.json"))

        scene_tracks.append(
            TimelineSceneTrack(
                scene_id=scene.id,
                start_frame=sf,
                duration_frames=duration_frames,
                asset_path=asset_path,
                transition="cut",
            )
        )
        if scene.sfx_tag:
            sfx_events.append(
                TimelineSfxEvent(
                    sfx_tag=_resolve_sfx_tag(scene.sfx_tag, project_root),
                    start_frame=sf,
                    volume_db=-6.0,
                )
            )

    # Punctuation-first subtitle track (channel-configured word range, 0 merged sentences, tail locked to total_frames)
    audio_profile = load_audio_profile(script.channel_id, project_root=project_root)
    sub_range = audio_profile.get("subtitle_words_range")
    if isinstance(sub_range, list) and len(sub_range) == 2:
        sub_min = max(2, int(sub_range[0]))
        sub_max = max(sub_min, int(sub_range[1]))
    else:
        sub_min = 4
        sub_max = max(4, min(6, words_per_subtitle))

    subtitles: list[TimelineSubtitleTrack] = []
    grouped_chunks = chunk_words_punctuation_first(
        alignment.words,
        min_words=sub_min,
        max_words=sub_max,
    )
    for c_idx, chunk in enumerate(grouped_chunks):
        sf = max(0, int(round(chunk[0].start * fps)))
        if c_idx == len(grouped_chunks) - 1:
            ef = total_frames
        else:
            ef = min(total_frames, max(sf + 1, int(round(chunk[-1].end * fps))))
        subtitles.append(
            TimelineSubtitleTrack(
                text=" ".join(w.word for w in chunk),
                start_frame=sf,
                end_frame=max(sf + 1, ef),
            )
        )

    timeline = TimelineDocument(
        fps=fps,
        width=width,
        height=height,
        total_frames=total_frames,
        audio_path=audio_path,
        bgm_path=bgm_path,
        scenes=scene_tracks,
        subtitles=subtitles,
        sfx_events=sfx_events,
    )

    out_path = episode_dir / "timeline.json"
    out_path.write_text(timeline.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return timeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build validated timeline.json for Remotion.")
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args(argv)

    tl = build_timeline(args.episode_dir.resolve(), fps=args.fps)
    print(f"[timeline_builder] Wrote timeline.json ({tl.width}x{tl.height} @ {tl.fps}fps, {tl.total_frames} frames)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
