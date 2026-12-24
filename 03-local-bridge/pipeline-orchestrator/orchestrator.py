#!/usr/bin/env python3
"""Stage-based Pipeline Orchestrator (0 token State Machine) for auto-video-system.

Manages isolated episode workspaces under `_runtime/episodes/<channel_id>/<episode_id>/`,
checkpoints progress in `state.json`, executes all 5 stages end-to-end, and validates
Pydantic v2 schemas at every stage boundary.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "01-skills-and-governance" / "schemas"
SCRIPT_GATE_DIR = PROJECT_ROOT / "04-video-factory" / "01-script-and-loop"
AUDIO_SYNC_DIR = PROJECT_ROOT / "04-video-factory" / "02-audio-and-sync"
ASSET_FACTORY_DIR = PROJECT_ROOT / "04-video-factory" / "03-asset-factory"
REMOTION_DIR = PROJECT_ROOT / "04-video-factory" / "04-remotion-compositor"
PACKAGER_DIR = PROJECT_ROOT / "04-video-factory" / "05-finishing-packaging"

for p in (
    str(SCHEMAS_DIR),
    str(SCRIPT_GATE_DIR),
    str(AUDIO_SYNC_DIR),
    str(ASSET_FACTORY_DIR),
    str(REMOTION_DIR),
    str(PACKAGER_DIR),
):
    if p not in sys.path:
        sys.path.insert(0, p)

from asset_factory import run_asset_factory  # noqa: E402
from audio_processor import run_audio_sync_stage  # noqa: E402
from models import (  # noqa: E402
    AlignmentDocument,
    AuditLogDocument,
    ScriptDocument,
    TimelineDocument,
    TopicBrief,
)
from packager import run_finishing_stage  # noqa: E402
from qa_validator import check_clean_package, run_qa_validation  # noqa: E402
from render_runner import run_remotion_stage  # noqa: E402
from script_gate import evaluate_script  # noqa: E402

STAGES = (
    "01_script_gate",
    "02_audio_sync",
    "03_assets",
    "04_remotion",
    "05_finishing",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_dotenv_val(key: str, default: str = "") -> str:
    env_val = os.environ.get(key)
    if env_val:
        return env_val.strip()
    env_file = PROJECT_ROOT / ".env"
    if env_file.is_file():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == key:
                return v.strip().strip('"').strip("'")
    return default


def _load_topic_brief_source(brief_arg: str) -> TopicBrief:
    p = Path(brief_arg)
    if p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        return TopicBrief.model_validate(data)

    if brief_arg.isdigit():
        api_url = _read_dotenv_val("VPS_API_URL", "http://127.0.0.1:8000").rstrip("/")
        api_secret = _read_dotenv_val("VPS_API_SECRET", "change_me_secret")
        resp = httpx.get(
            f"{api_url}/api/jobs/{brief_arg}/topic-brief",
            headers={"X-API-Key": api_secret},
            timeout=15.0,
        )
        resp.raise_for_status()
        return TopicBrief.model_validate(resp.json())

    raise FileNotFoundError(f"Brief source not found as file or numeric job_id: {brief_arg}")


def init_episode(
    channel_id: str,
    episode_id: str,
    brief_source: str,
    *,
    episodes_root: Path | None = None,
) -> Path:
    """Create isolated episode workspace, write validated topic_brief.json and initial state.json."""
    base = (episodes_root or (PROJECT_ROOT / "_runtime" / "episodes")).resolve()
    ep_dir = base / channel_id / episode_id
    for sub in ("assets", "qa_frames", "output"):
        (ep_dir / sub).mkdir(parents=True, exist_ok=True)

    brief = _load_topic_brief_source(brief_source)
    (ep_dir / "topic_brief.json").write_text(
        brief.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )

    state = {
        "schema_version": "1.0",
        "channel_id": channel_id,
        "episode_id": episode_id,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "stages": {
            stage: {
                "status": "PENDING",
                "completed_at": None,
                "outputs": {},
                "error": None,
            }
            for stage in STAGES
        },
    }
    (ep_dir / "state.json").write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return ep_dir


def load_state(episode_dir: Path) -> dict[str, Any]:
    state_file = episode_dir / "state.json"
    if not state_file.is_file():
        raise FileNotFoundError(f"state.json not found in {episode_dir}")
    return json.loads(state_file.read_text(encoding="utf-8"))


def save_state(episode_dir: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = utc_now_iso()
    (episode_dir / "state.json").write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def run_pipeline(
    episode_dir: Path,
    *,
    from_stage: str | None = None,
    resume: bool = False,
    min_hook_score: float = 55.0,
    tts_mode: str | None = None,
    whisper_engine: str | None = None,
    asset_mode: str = "auto",
    render_mode: str = "remotion",
) -> dict[str, Any]:
    """Run all 5 stages sequentially with checkpointing and Pydantic boundary validation."""
    state = load_state(episode_dir)

    start_idx = 0
    if from_stage:
        if from_stage not in STAGES:
            raise ValueError(f"Unknown stage '{from_stage}'. Valid: {', '.join(STAGES)}")
        start_idx = STAGES.index(from_stage)
    elif resume:
        for idx, st in enumerate(STAGES):
            if state["stages"][st]["status"] != "DONE":
                start_idx = idx
                break

    for stage in STAGES[start_idx:]:
        stage_rec = state["stages"][stage]
        if resume and not from_stage and stage_rec["status"] == "DONE":
            continue

        stage_rec["status"] = "RUNNING"
        stage_rec["error"] = None
        save_state(episode_dir, state)

        try:
            if stage == "01_script_gate":
                script_file = episode_dir / "script.json"
                if not script_file.is_file():
                    raise FileNotFoundError(f"Missing {script_file}; create script.json first.")
                ScriptDocument.model_validate(json.loads(script_file.read_text(encoding="utf-8")))
                report = evaluate_script(script_file, min_hook_score=min_hook_score)
                if report["status"] != "PASSED":
                    raise RuntimeError("Script Gate FAILED: " + "; ".join(report["reasons"]))
                stage_rec["outputs"] = {
                    "script_gate_report": str(episode_dir / "script_gate_report.json"),
                    "hook_verdict": report["hook_result"]["verdict"],
                    "warnings": report.get("warnings", []),
                }
            elif stage == "02_audio_sync":
                res = run_audio_sync_stage(
                    episode_dir,
                    tts_mode=tts_mode,
                    whisper_engine=whisper_engine,
                )
                align_file = Path(res["alignment_json"])
                AlignmentDocument.model_validate(json.loads(align_file.read_text(encoding="utf-8")))
                stage_rec["outputs"] = res
            elif stage == "03_assets":
                res = run_asset_factory(episode_dir, asset_mode=asset_mode)
                manifest_file = Path(res["assets_manifest_json"])
                if not manifest_file.is_file():
                    raise FileNotFoundError(f"Missing {manifest_file}")
                stage_rec["outputs"] = res
            elif stage == "04_remotion":
                res = run_remotion_stage(episode_dir, render_mode=render_mode)
                tl_file = Path(res["timeline_json"])
                TimelineDocument.model_validate(json.loads(tl_file.read_text(encoding="utf-8")))
                stage_rec["outputs"] = res
            elif stage == "05_finishing":
                qa_rep_path = episode_dir / "qa_report.json"
                if qa_rep_path.is_file():
                    qa_rep = json.loads(qa_rep_path.read_text(encoding="utf-8"))
                    if qa_rep.get("status") != "PASSED":
                        raise RuntimeError(
                            f"Blocked Stage 05_finishing: qa_report.json status={qa_rep.get('status')} "
                            f"(failed={qa_rep.get('failed_gates')})"
                        )
                res = run_finishing_stage(episode_dir)
                pkg_check = check_clean_package(episode_dir)
                if not pkg_check["passed"]:
                    raise RuntimeError("Stage 05 clean package QA FAILED: " + "; ".join(pkg_check["issues"]))
                audit_file = Path(res["audit_log_json"])
                AuditLogDocument.model_validate(json.loads(audit_file.read_text(encoding="utf-8")))
                stage_rec["outputs"] = res

            stage_rec["status"] = "DONE"
            stage_rec["completed_at"] = utc_now_iso()
            save_state(episode_dir, state)
        except Exception as exc:
            stage_rec["status"] = "FAILED"
            stage_rec["error"] = str(exc)
            save_state(episode_dir, state)
            return state

    return state


def print_status_table(episode_dir: Path) -> int:
    state = load_state(episode_dir)
    print(f"Episode: {state['channel_id']}/{state['episode_id']} ({episode_dir})")
    headers = ("STAGE", "STATUS", "COMPLETED_AT", "NOTE / ERROR")
    rows = []
    for st in STAGES:
        rec = state["stages"].get(st, {})
        rows.append(
            (
                st,
                str(rec.get("status", "PENDING")),
                str(rec.get("completed_at") or "-")[:19],
                str(rec.get("error") or ("OK" if rec.get("status") == "DONE" else "-")),
            )
        )
    widths = [max(len(headers[i]), *(len(r[i]) for r in rows)) for i in range(4)]
    widths[3] = min(widths[3], 60)
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    fmt = "| " + " | ".join(f"{{:<{w}}}" for w in widths) + " |"
    print(sep)
    print(fmt.format(*headers))
    print(sep)
    for row in rows:
        note = row[3] if len(row[3]) <= widths[3] else row[3][: widths[3] - 3] + "..."
        print(fmt.format(row[0], row[1], row[2], note))
    print(sep)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pipeline Orchestrator for auto-video-system (Stages 1-5).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-episode", help="Initialize isolated episode directory & state.json.")
    p_init.add_argument("--channel", required=True, help="Channel ID (e.g. ch_template_001)")
    p_init.add_argument("--episode", required=True, help="Episode ID (e.g. ep_001)")
    p_init.add_argument("--brief", required=True, help="Path to topic_brief.json OR numeric job_id from Research API")
    p_init.add_argument("--episodes-root", type=Path, default=None, help="Override episodes root dir")

    p_run = sub.add_parser("run", help="Run pipeline stages with checkpointing.")
    p_run.add_argument("--episode-dir", type=Path, required=True, help="Episode workspace directory")
    p_run.add_argument("--from-stage", choices=STAGES, default=None, help="Start execution from a specific stage")
    p_run.add_argument("--resume", action="store_true", help="Resume from first non-DONE stage")
    p_run.add_argument("--min-hook-score", type=float, default=55.0, help="Min hookscore.py verdict")
    p_run.add_argument("--tts-mode", choices=["api", "cli", "python", "mock"], default=None)
    p_run.add_argument("--whisper-engine", choices=["whisperx", "faster-whisper", "cli", "mock"], default=None)
    p_run.add_argument("--asset-mode", choices=["auto", "mock"], default="auto")
    p_run.add_argument("--render-mode", choices=["remotion", "ffmpeg-fallback"], default="remotion")

    p_stat = sub.add_parser("status", help="Display stage status table for an episode.")
    p_stat.add_argument("--episode-dir", type=Path, required=True, help="Episode workspace directory")

    args = parser.parse_args(argv)
    if args.command == "init-episode":
        ep_dir = init_episode(args.channel, args.episode, args.brief, episodes_root=args.episodes_root)
        print(f"[orchestrator] Initialized episode workspace: {ep_dir}")
        return 0
    if args.command == "run":
        state = run_pipeline(
            args.episode_dir.resolve(),
            from_stage=args.from_stage,
            resume=args.resume,
            min_hook_score=args.min_hook_score,
            tts_mode=args.tts_mode,
            whisper_engine=args.whisper_engine,
            asset_mode=args.asset_mode,
            render_mode=args.render_mode,
        )
        print_status_table(args.episode_dir.resolve())
        failed = any(rec["status"] == "FAILED" for rec in state["stages"].values())
        return 1 if failed else 0
    if args.command == "status":
        return print_status_table(args.episode_dir.resolve())
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
