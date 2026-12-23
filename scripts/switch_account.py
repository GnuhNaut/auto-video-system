#!/usr/bin/env python3
"""Multi-account profile rotation helper for Antigravity workspaces.

Manages `_runtime/agent-profiles/accounts_pool.json` using Python 3.10+ stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_remaining(delta: timedelta) -> str:
    total_seconds = max(0, int(delta.total_seconds()))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours}h {minutes:02d}m {seconds:02d}s"


def read_dotenv(dotenv_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not dotenv_path.is_file():
        return values
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


def resolve_antigravity_bin(project_root: Path) -> str | None:
    env_bin = os.environ.get("ANTIGRAVITY_BIN", "").strip()
    if env_bin:
        return env_bin
    dotenv = read_dotenv(project_root / ".env")
    dotenv_bin = dotenv.get("ANTIGRAVITY_BIN", "").strip()
    if dotenv_bin:
        return dotenv_bin
    return shutil.which("antigravity")


def pool_path_for(project_root: Path) -> Path:
    return project_root / "_runtime" / "agent-profiles" / "accounts_pool.json"


def example_pool_path_for(project_root: Path) -> Path:
    return project_root / "scripts" / "accounts_pool.example.json"


def load_pool(pool_path: Path) -> dict[str, Any]:
    if not pool_path.is_file():
        raise FileNotFoundError(
            f"Pool file not found at {pool_path}. Run 'python scripts/switch_account.py setup-pool' first."
        )
    return json.loads(pool_path.read_text(encoding="utf-8"))


def save_pool(pool_path: Path, data: dict[str, Any]) -> None:
    pool_path.parent.mkdir(parents=True, exist_ok=True)
    pool_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def refresh_cooldowns(pool: dict[str, Any], now: datetime) -> None:
    for acc in pool.get("accounts", []):
        if acc.get("status") == "cooldown":
            until = parse_iso_utc(acc.get("cooldown_until"))
            if until is None or until <= now:
                acc["status"] = "ready"
                acc["cooldown_until"] = None


def is_antigravity_running(antigravity_bin: str | None = None) -> bool:
    """Check whether an Antigravity process is currently running."""
    exe_name = Path(antigravity_bin).name.lower() if antigravity_bin else "antigravity"
    stem = Path(exe_name).stem.lower()
    system = platform.system().lower()

    try:
        if system == "windows":
            proc = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            if proc.returncode != 0:
                return False
            for line in proc.stdout.splitlines():
                if not line.strip():
                    continue
                first_col = line.split(",", 1)[0].strip().strip('"').lower()
                if first_col in {exe_name, f"{stem}.exe"} or "antigravity" in first_col:
                    return True
            return False
        else:
            proc = subprocess.run(
                ["ps", "-A", "-o", "comm="],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            if proc.returncode != 0:
                return False
            for line in proc.stdout.splitlines():
                comm = Path(line.strip()).name.lower()
                if comm in {exe_name, stem} or "antigravity" in comm:
                    return True
            return False
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return False


def launch_antigravity(antigravity_bin: str, profile_dir: Path, project_root: Path) -> None:
    profile_dir.mkdir(parents=True, exist_ok=True)
    cmd = [antigravity_bin, "--user-data-dir", str(profile_dir), str(project_root)]
    subprocess.Popen(cmd, start_new_session=True)


def cmd_setup_pool(project_root: Path) -> int:
    dst = pool_path_for(project_root)
    src = example_pool_path_for(project_root)
    if dst.exists():
        print(f"[switch_account] Pool already exists at {dst} (not overwritten).")
        return 0
    if not src.is_file():
        print(f"[switch_account] Example pool not found at {src}.", file=sys.stderr)
        return 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    print(f"[switch_account] Created accounts pool at {dst}.")
    return 0


def cmd_status(project_root: Path, now: datetime | None = None) -> int:
    now = now or utc_now()
    pool_path = pool_path_for(project_root)
    try:
        pool = load_pool(pool_path)
    except FileNotFoundError as exc:
        print(f"[switch_account] {exc}", file=sys.stderr)
        return 1

    refresh_cooldowns(pool, now)
    active_id = pool.get("active_id")

    headers = ("ID", "LABEL", "STATUS", "COOLDOWN REMAINING")
    rows: list[tuple[str, str, str, str]] = []
    for acc in pool.get("accounts", []):
        acc_id = str(acc.get("id", ""))
        label = str(acc.get("label", ""))
        status = str(acc.get("status", "unknown"))
        if acc_id == active_id and status != "active":
            status = "active"
        until = parse_iso_utc(acc.get("cooldown_until"))
        if status == "cooldown" and until is not None and until > now:
            remaining = format_remaining(until - now)
        else:
            remaining = "-"
        rows.append((acc_id, label, status, remaining))

    widths = [
        max(len(headers[i]), *(len(r[i]) for r in rows)) if rows else len(headers[i])
        for i in range(4)
    ]
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    fmt = "| " + " | ".join(f"{{:<{w}}}" for w in widths) + " |"

    print(sep)
    print(fmt.format(*headers))
    print(sep)
    for row in rows:
        print(fmt.format(*row))
    print(sep)
    return 0


def cmd_init(project_root: Path, acc_id: str) -> int:
    pool_path = pool_path_for(project_root)
    try:
        pool = load_pool(pool_path)
    except FileNotFoundError as exc:
        print(f"[switch_account] {exc}", file=sys.stderr)
        return 1

    accounts = pool.get("accounts", [])
    if not any(acc.get("id") == acc_id for acc in accounts):
        print(f"[switch_account] Account '{acc_id}' not found in {pool_path}.", file=sys.stderr)
        return 1

    profile_dir = project_root / "_runtime" / "agent-profiles" / acc_id
    profile_dir.mkdir(parents=True, exist_ok=True)

    antigravity_bin = resolve_antigravity_bin(project_root)
    if not antigravity_bin:
        print(
            f"[switch_account] Created profile directory {profile_dir}, "
            "but ANTIGRAVITY_BIN is not set in .env or environment.",
            file=sys.stderr,
        )
        return 1

    launch_antigravity(antigravity_bin, profile_dir, project_root)
    print(f"[switch_account] Launched Antigravity for initial login of '{acc_id}' ({profile_dir}).")
    return 0


def cmd_next(
    project_root: Path,
    cooldown_hours: float,
    force_check_skip: bool = False,
    now: datetime | None = None,
) -> int:
    if cooldown_hours < 0:
        print("[switch_account] --cooldown must be >= 0.", file=sys.stderr)
        return 1

    now = now or utc_now()
    pool_path = pool_path_for(project_root)
    try:
        pool = load_pool(pool_path)
    except FileNotFoundError as exc:
        print(f"[switch_account] {exc}", file=sys.stderr)
        return 1

    antigravity_bin = resolve_antigravity_bin(project_root)
    if not force_check_skip and is_antigravity_running(antigravity_bin):
        print(
            "[switch_account] WARNING: Antigravity is still running. "
            "Close Antigravity completely before switching accounts to avoid opening 2 windows on the same repo "
            "(or pass --force-check-skip to override).",
            file=sys.stderr,
        )
        return 1

    accounts: list[dict[str, Any]] = pool.get("accounts", [])
    if not accounts:
        print("[switch_account] No accounts configured in pool.", file=sys.stderr)
        return 1

    refresh_cooldowns(pool, now)

    current_id = pool.get("active_id")
    current_idx = next((i for i, acc in enumerate(accounts) if acc.get("id") == current_id), -1)

    # Put current account on cooldown
    cooldown_until = (now + timedelta(hours=cooldown_hours)).isoformat()
    if current_idx >= 0:
        accounts[current_idx]["status"] = "cooldown"
        accounts[current_idx]["cooldown_until"] = cooldown_until

    # Select next ready account in round-robin order
    ordered_indices = (
        list(range(current_idx + 1, len(accounts))) + list(range(0, max(current_idx, 0)))
        if current_idx >= 0
        else list(range(len(accounts)))
    )
    next_acc: dict[str, Any] | None = None
    for idx in ordered_indices:
        candidate = accounts[idx]
        if candidate.get("status") == "ready":
            next_acc = candidate
            break

    if next_acc is None:
        # Find earliest cooldown expiry to inform the user
        expiries = [
            parse_iso_utc(acc.get("cooldown_until"))
            for acc in accounts
            if acc.get("cooldown_until")
        ]
        valid_expiries = [dt for dt in expiries if dt is not None]
        if valid_expiries:
            earliest = min(valid_expiries)
            rem = format_remaining(earliest - now)
            print(f"[switch_account] No ready accounts available. Earliest cooldown ends in {rem}.", file=sys.stderr)
        else:
            print("[switch_account] No ready accounts available.", file=sys.stderr)
        return 1

    next_id = str(next_acc["id"])
    next_acc["status"] = "active"
    next_acc["cooldown_until"] = None
    pool["active_id"] = next_id
    save_pool(pool_path, pool)

    profile_dir = project_root / "_runtime" / "agent-profiles" / next_id
    profile_dir.mkdir(parents=True, exist_ok=True)

    if not antigravity_bin:
        print(
            f"[switch_account] Switched active account to '{next_id}' (old: '{current_id}' on {cooldown_hours}h cooldown), "
            "but ANTIGRAVITY_BIN is not set so Antigravity was not launched.",
            file=sys.stderr,
        )
        return 1

    launch_antigravity(antigravity_bin, profile_dir, project_root)
    print(
        f"[switch_account] Switched '{current_id}' -> '{next_id}' "
        f"(cooldown: {cooldown_hours}h). Launched Antigravity with profile {profile_dir}."
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage and rotate Antigravity account profiles.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Project root directory (defaults to repository root).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("setup-pool", help="Create _runtime/agent-profiles/accounts_pool.json from example.")
    sub.add_parser("status", help="Show status and cooldown remaining for all accounts.")

    p_init = sub.add_parser("init", help="Create profile dir and launch Antigravity for first login.")
    p_init.add_argument("acc_id", help="Account ID from accounts_pool.json.")

    p_next = sub.add_parser("next", help="Cooldown current account and switch to next ready account.")
    p_next.add_argument("--cooldown", type=float, required=True, help="Cooldown duration in hours for current account.")
    p_next.add_argument(
        "--force-check-skip",
        action="store_true",
        help="Skip checking whether Antigravity is still running.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    project_root = args.root.resolve()

    if args.command == "setup-pool":
        return cmd_setup_pool(project_root)
    if args.command == "status":
        return cmd_status(project_root)
    if args.command == "init":
        return cmd_init(project_root, args.acc_id)
    if args.command == "next":
        return cmd_next(project_root, args.cooldown, force_check_skip=args.force_check_skip)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
