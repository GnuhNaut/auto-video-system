#!/usr/bin/env python3
"""Bootstrap environment & workspace structure checker for auto-video-system.

Uses Python 3.10+ standard library only. Never installs or modifies system tools.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CheckResult:
    category: str
    item: str
    status: str  # OK | WARNING | MISSING
    detail: str


def run_cmd(cmd: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        output = (proc.stdout or "").strip() or (proc.stderr or "").strip()
        return proc.returncode, output
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "Timed out"
    except OSError as exc:
        return 1, str(exc)


def first_line(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def check_tool(name: str, version_args: list[str], executable: str | None = None) -> CheckResult:
    exe = executable or name
    resolved = shutil.which(exe)
    if not resolved and name == "python":
        resolved = sys.executable
    if not resolved and name == "pytest":
        # Fallback: check python -m pytest
        code, out = run_cmd([sys.executable, "-m", "pytest", "--version"])
        if code == 0:
            return CheckResult("Tool", name, "OK", first_line(out))
        return CheckResult("Tool", name, "MISSING", "Not found in PATH or current Python env")
    if not resolved:
        return CheckResult("Tool", name, "MISSING", "Not found in PATH")

    code, out = run_cmd([resolved, *version_args])
    if code == 0:
        return CheckResult("Tool", name, "OK", first_line(out))
    return CheckResult("Tool", name, "WARNING", f"Found at {resolved}, version check failed ({first_line(out)})")


def check_ffmpeg_nvenc() -> CheckResult:
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        return CheckResult("GPU Encoder", "h264_nvenc", "MISSING", "Skipped (ffmpeg not installed)")
    code, out = run_cmd([ffmpeg_path, "-hide_banner", "-encoders"])
    if code != 0:
        return CheckResult("GPU Encoder", "h264_nvenc", "WARNING", "Could not query ffmpeg encoders")
    if "h264_nvenc" in out:
        return CheckResult("GPU Encoder", "h264_nvenc", "OK", "Available (NVIDIA NVENC supported)")
    return CheckResult("GPU Encoder", "h264_nvenc", "WARNING", "Not available (will fall back to CPU libx264)")


def check_structure(project_root: Path) -> list[CheckResult]:
    results: list[CheckResult] = []
    required_paths = [
        ("_sandbox/", project_root / "_sandbox", True),
        ("_runtime/", project_root / "_runtime", True),
        (".antigravityrules", project_root / ".antigravityrules", False),
    ]
    for label, path, is_dir in required_paths:
        if is_dir and path.is_dir():
            results.append(CheckResult("Structure", label, "OK", str(path)))
        elif not is_dir and path.is_file():
            results.append(CheckResult("Structure", label, "OK", str(path)))
        else:
            results.append(CheckResult("Structure", label, "MISSING", f"Expected at {path}"))
    return results


def print_table(results: list[CheckResult]) -> None:
    headers = ("CATEGORY", "ITEM", "STATUS", "DETAIL")
    rows = [(r.category, r.item, r.status, r.detail) for r in results]
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in rows))
        for i in range(4)
    ]
    # Cap detail column width for readability
    widths[3] = min(widths[3], 72)

    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    fmt = "| " + " | ".join(f"{{:<{w}}}" for w in widths) + " |"

    print(sep)
    print(fmt.format(*headers))
    print(sep)
    for row in rows:
        detail = row[3] if len(row[3]) <= widths[3] else row[3][: widths[3] - 3] + "..."
        print(fmt.format(row[0], row[1], row[2], detail))
    print(sep)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check tools and directory structure for auto-video-system.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Project root directory (defaults to repository root).",
    )
    args = parser.parse_args(argv)
    project_root = args.root.resolve()

    results: list[CheckResult] = [
        check_tool("git", ["--version"]),
        check_tool("python", ["--version"]),
        check_tool("node", ["--version"]),
        check_tool("npm", ["--version"]),
        check_tool("ffmpeg", ["-version"]),
        check_ffmpeg_nvenc(),
        check_tool("yt-dlp", ["--version"]),
        check_tool("pytest", ["--version"]),
        *check_structure(project_root),
    ]

    print(f"auto-video-system Bootstrap Check (root: {project_root})")
    print_table(results)

    ok_count = sum(1 for r in results if r.status == "OK")
    warn_count = sum(1 for r in results if r.status == "WARNING")
    miss_count = sum(1 for r in results if r.status == "MISSING")
    print(f"Summary: {ok_count} OK, {warn_count} WARNING, {miss_count} MISSING")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
