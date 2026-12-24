#!/usr/bin/env python3
"""Stage 4a: Timeline Builder — merges script, alignment, assets_manifest, and brand-dna into timeline.json."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
ASSET_DIR = PROJECT_ROOT / "04-video-factory" / "03-asset-factory"

for p in (str(SCHEMAS_DIR), str(ASSET_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from asset_factory import load_brand_dna  # noqa: E402
from models import (  # noqa: E402
    AlignmentDocument,
    ScriptDocument,
    TimelineDocument,
    TimelineSceneTrack,
    TimelineSfxEvent,
    TimelineSubtitleTrack,
    WordTiming,
)


def _find_default_bgm(project_root: Path = PROJECT_ROOT) -> str | None:
    bgm_dir = project_root / "_runtime" / "media-library" / "bgm"
    if not bgm_dir.is_dir():
        return None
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


def _group_words_for_subtitles(
    words: list[WordTiming],
    *,
    max_words: int = 6,
) -> list[list[WordTiming]]:
    """Group aligned words into balanced 5-7 word subtitle beats (never ragged 2-3 word fragments)."""
    if not words:
        return []
    limit = max(5, min(7, max_words))
    chunks: list[list[WordTiming]] = []
    cur: list[WordTiming] = []

    for idx, w in enumerate(words):
        cur.append(w)
        ends_sentence = bool(re.search(r"[.?!;:]$", w.word))
        ends_clause = w.word.endswith(",")
        next_w = words[idx + 1] if idx + 1 < len(words) else None
        remaining = len(words) - 1 - idx

        if ends_sentence and len(cur) >= 4:
            chunks.append(cur)
            cur = []
        elif ends_clause and len(cur) >= 5:
            chunks.append(cur)
            cur = []
        elif len(cur) >= 7:
            chunks.append(cur)
            cur = []
        elif len(cur) >= limit:
            if next_w and re.search(r"[.?!;:,]$", next_w.word):
                continue
            if remaining >= 4:
                chunks.append(cur)
                cur = []

    if cur:
        chunks.append(cur)

    if len(chunks) >= 2 and len(chunks[-1]) <= 3 and len(chunks[-2]) + len(chunks[-1]) <= 8:
        chunks[-2].extend(chunks[-1])
        chunks.pop()

    return chunks


def build_timeline(
    episode_dir: Path,
    *,
    fps: int = 30,
    words_per_subtitle: int = 6,
    project_root: Path = PROJECT_ROOT,
) -> TimelineDocument:
    """Build and validate timeline.json from Stage 1-3 episode artifacts."""
    script = ScriptDocument.model_validate(
        json.loads((episode_dir / "script.json").read_text(encoding="utf-8"))
    )
    alignment = AlignmentDocument.model_validate(
        json.loads((episode_dir / "alignment.json").read_text(encoding="utf-8"))
    )
    manifest = json.loads((episode_dir / "assets_manifest.json").read_text(encoding="utf-8"))
    _ = load_brand_dna(script.channel_id, project_root=project_root)

    width, height = (1080, 1920) if script.aspect_ratio == "9:16" else (1920, 1080)
    total_frames = max(fps, int(math.ceil(alignment.duration_sec * fps)))

    voice_clean = episode_dir / "assets" / "voice_clean.wav"
    audio_path = str(voice_clean.resolve() if voice_clean.is_file() else voice_clean)
    bgm_path = _find_default_bgm(project_root)

    # Partition alignment words across scenes (exact word boundary when script-mapped)
    total_words = len(alignment.words)
    scene_word_counts = [max(1, len(re.findall(r"\S+", s.text))) for s in script.scenes]
    sum_scene_words = sum(scene_word_counts)
    exact_mapping = sum_scene_words == total_words

    scene_tracks: list[TimelineSceneTrack] = []
    sfx_events: list[TimelineSfxEvent] = []
    manifest_scenes: dict[str, Any] = manifest.get("scenes", {})

    cursor_word = 0
    cursor_frame = 0
    num_scenes = len(script.scenes)

    for idx, scene in enumerate(script.scenes):
        if idx == num_scenes - 1:
            end_frame = total_frames
        else:
            share = (
                scene_word_counts[idx]
                if exact_mapping
                else max(1, round((scene_word_counts[idx] / sum_scene_words) * total_words))
            )
            next_word_idx = min(total_words - 1, cursor_word + share - 1)
            end_sec = alignment.words[next_word_idx].end
            end_frame = min(
                total_frames - (num_scenes - 1 - idx),
                max(cursor_frame + 1, int(round(end_sec * fps))),
            )
            cursor_word = min(total_words - 1, next_word_idx + 1)

        duration_frames = max(1, end_frame - cursor_frame)
        asset_entry = manifest_scenes.get(scene.id, {})
        asset_path = str(asset_entry.get("asset_path") or (episode_dir / "assets" / f"{scene.id}_card.json"))

        scene_tracks.append(
            TimelineSceneTrack(
                scene_id=scene.id,
                start_frame=cursor_frame,
                duration_frames=duration_frames,
                asset_path=asset_path,
                transition="cut",
            )
        )
        if scene.sfx_tag:
            sfx_events.append(
                TimelineSfxEvent(
                    sfx_tag=_resolve_sfx_tag(scene.sfx_tag, project_root),
                    start_frame=cursor_frame,
                    volume_db=-6.0,
                )
            )
        cursor_frame = end_frame

    # Build word-synced subtitle track (5-7 words/beat) and lock final subtitle end_frame to total_frames
    subtitles: list[TimelineSubtitleTrack] = []
    grouped_chunks = _group_words_for_subtitles(alignment.words, max_words=words_per_subtitle)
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
