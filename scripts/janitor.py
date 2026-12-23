#!/usr/bin/env python3
"""Workspace hygiene & Clean Gate script for auto-video-system.

Uses Python 3.10+ standard library only.
"""

from __future__ import annotations

import argparse
import fnmatch
import shutil
import subprocess
import sys
from pathlib import Path

ALLOWED_ROOT_FILES = {
    ".antigravityrules",
    ".gitignore",
    ".env.example",
    "README.md",
    "requirements.txt",
    "system-prompt-giai-đoạn-1.md",
}

ALLOWED_ROOT_DIRS = {
    "scripts",
    "system-prompt",
    "_sandbox",
    "_runtime",
    "01-skills-and-governance",
    "02-research-vps",
    "03-local-bridge",
    "04-video-factory",
    "05-channel-ops-and-feedback",
}

JUNK_BASENAME_PATTERNS = (
    "*.tmp",
    "*.log",
    "*.bak",
    "*.orig",
    "debug_*",
    "tmp_*",
    "scratch_*",
)


def clean_directory_keep_gitkeep(target_dir: Path) -> int:
    """Remove all files and subdirectories in target_dir except .gitkeep."""
    if not target_dir.exists():
        return 0
    removed = 0
    for entry in target_dir.iterdir():
        if entry.name == ".gitkeep":
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
        removed += 1
    return removed


def _parse_porcelain_line(line: str) -> tuple[str, str]:
    status = line[:2]
    path_str = line[3:].strip()
    # Handle quoted paths returned by git when filenames contain non-ASCII chars
    if len(path_str) >= 2 and path_str.startswith('"') and path_str.endswith('"'):
        try:
            path_str = path_str[1:-1].encode("utf-8").decode("unicode_escape").encode("latin1").decode("utf-8")
        except Exception:
            path_str = path_str[1:-1]
    if " -> " in path_str:
        path_str = path_str.split(" -> ", 1)[1]
    return status, path_str.replace("\\", "/")


def _is_junk_path(rel_path: str) -> str | None:
    norm = rel_path.rstrip("/")
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return None
    name = parts[-1]

    # Never allow agent-profiles contents (other than .gitkeep) to show up in git status
    if len(parts) >= 2 and parts[0] == "_runtime" and parts[1] == "agent-profiles" and name != ".gitkeep":
        return "Sensitive runtime agent-profiles file exposed to Git"

    # Stray test_* files outside a tests/ directory
    if name.startswith("test_") and "tests" not in parts[:-1]:
        return "Stray test_* file outside tests/ directory"

    # Junk filename patterns anywhere
    for pattern in JUNK_BASENAME_PATTERNS:
        if fnmatch.fnmatch(name, pattern):
            return f"Matches junk pattern '{pattern}'"

    # Unexpected untracked file or directory at repository root
    if len(parts) == 1:
        if rel_path.endswith("/"):
            if name not in ALLOWED_ROOT_DIRS:
                return "Unexpected directory at repository root"
        else:
            if name not in ALLOWED_ROOT_FILES and name not in ALLOWED_ROOT_DIRS:
                return "Unexpected untracked file at repository root"

    return None


def run_check(project_root: Path) -> tuple[bool, list[str]]:
    violations: list[str] = []

    # 1. Sandbox must be empty except .gitkeep
    sandbox_dir = project_root / "_sandbox"
    if sandbox_dir.is_dir():
        for entry in sorted(sandbox_dir.iterdir()):
            if entry.name != ".gitkeep":
                violations.append(f"_sandbox/{entry.name} (leftover sandbox item; run --clean-sandbox)")

    # 2. Check git status --porcelain for untracked/stray junk files
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotePath=false", "status", "--porcelain", "-uall"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired) as exc:
        violations.append(f"git status failed: {exc}")
        return False, violations

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        violations.append(f"git status returned {proc.returncode}: {err}")
        return False, violations

    for raw_line in proc.stdout.splitlines():
        if not raw_line.strip():
            continue
        status, rel_path = _parse_porcelain_line(raw_line)
        # Check untracked files and any newly added/exposed junk
        if status == "??" or status.startswith("A"):
            reason = _is_junk_path(rel_path)
            if reason:
                violations.append(f"{rel_path} ({reason})")

    return len(violations) == 0, violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Clean sandbox/tmp and run Clean Gate checks.")
    parser.add_argument("--clean-sandbox", action="store_true", help="Remove all items in _sandbox/ except .gitkeep.")
    parser.add_argument("--clean-tmp", action="store_true", help="Remove all items in _runtime/tmp/ except .gitkeep.")
    parser.add_argument("--check", action="store_true", help="Run Clean Gate check (exit 0 if clean, 1 if dirty).")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Project root directory (defaults to repository root).",
    )
    args = parser.parse_args(argv)
    project_root = args.root.resolve()

    if not (args.clean_sandbox or args.clean_tmp or args.check):
        parser.print_help()
        return 1

    if args.clean_sandbox:
        count = clean_directory_keep_gitkeep(project_root / "_sandbox")
        print(f"[janitor] Cleaned _sandbox/: removed {count} item(s).")

    if args.clean_tmp:
        count = clean_directory_keep_gitkeep(project_root / "_runtime" / "tmp")
        print(f"[janitor] Cleaned _runtime/tmp/: removed {count} item(s).")

    if args.check:
        is_clean, violations = run_check(project_root)
        if is_clean:
            print("[janitor] CLEAN GATE PASSED: Workspace is clean.")
            return 0
        print("[janitor] CLEAN GATE FAILED: Detected workspace hygiene violation(s):")
        for item in violations:
            print(f"  - {item}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
