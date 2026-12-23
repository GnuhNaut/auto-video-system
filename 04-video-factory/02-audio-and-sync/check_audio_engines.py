#!/usr/bin/env python3
"""CLI tool to inspect and optionally update local audio engines (VieNeu-TTS, Kokoro, Whisper)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from engine_discovery import (  # noqa: E402
    discover_audio_engines,
    fetch_pypi_latest_version,
    upgrade_installed_package,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check local availability of VieNeu-TTS, Kokoro, and Whisper.")
    parser.add_argument(
        "--update",
        action="store_true",
        help="Check latest PyPI versions and safely upgrade installed Python audio packages.",
    )
    args = parser.parse_args(argv)

    statuses = discover_audio_engines()
    headers = ("ENGINE", "STATUS", "INSTALLED", "MODE", "DETAIL")
    rows: list[tuple[str, str, str, str, str]] = []

    for st in statuses:
        status_str = "READY" if st.available else "MISSING"
        inst_str = f"{st.installed_pkg}=={st.installed_version}" if st.installed_pkg else (st.cli_path or "-")
        rows.append((st.name, status_str, inst_str, st.env_mode, st.note))

    widths = [max(len(headers[i]), *(len(r[i]) for r in rows)) for i in range(5)]
    widths[4] = min(widths[4], 68)
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    fmt = "| " + " | ".join(f"{{:<{w}}}" for w in widths) + " |"

    print("Audio & Sync Engine Discovery")
    print(sep)
    print(fmt.format(*headers))
    print(sep)
    for row in rows:
        detail = row[4] if len(row[4]) <= widths[4] else row[4][: widths[4] - 3] + "..."
        print(fmt.format(row[0], row[1], row[2], row[3], detail))
    print(sep)

    if args.update:
        print("\nChecking PyPI updates for installed Python packages...")
        for st in statuses:
            if not st.installed_pkg:
                print(f"  - {st.name}: skipped (not installed as a Python package in current env)")
                continue
            latest = fetch_pypi_latest_version(st.installed_pkg)
            print(f"  - {st.name} ({st.installed_pkg}): current={st.installed_version}, latest={latest or 'unknown'}")
            if latest and latest != st.installed_version:
                ok, msg = upgrade_installed_package(st.installed_pkg)
                print(f"    upgrade -> {'OK' if ok else 'FAILED'}: {msg}")
            else:
                print("    already up to date.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
