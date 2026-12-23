"""Unit tests for scripts/switch_account.py using pytest tmp_path."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import switch_account  # noqa: E402


def _setup_temp_project(tmp_path: Path) -> Path:
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    example_src = SCRIPTS_DIR / "accounts_pool.example.json"
    (scripts_dir / "accounts_pool.example.json").write_text(
        example_src.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("ANTIGRAVITY_BIN=/fake/antigravity\n", encoding="utf-8")
    return tmp_path


def test_setup_pool_creates_and_does_not_overwrite(tmp_path: Path) -> None:
    root = _setup_temp_project(tmp_path)
    assert switch_account.main(["--root", str(root), "setup-pool"]) == 0

    pool_file = root / "_runtime" / "agent-profiles" / "accounts_pool.json"
    assert pool_file.is_file()
    data = json.loads(pool_file.read_text(encoding="utf-8"))
    assert data["active_id"] == "acc_01"

    # Modify and verify setup-pool does not overwrite
    data["active_id"] = "acc_02"
    pool_file.write_text(json.dumps(data), encoding="utf-8")
    assert switch_account.main(["--root", str(root), "setup-pool"]) == 0
    assert json.loads(pool_file.read_text(encoding="utf-8"))["active_id"] == "acc_02"


def test_status_displays_accounts_and_cooldown(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _setup_temp_project(tmp_path)
    switch_account.cmd_setup_pool(root)

    now = datetime(2026, 12, 23, 12, 0, 0, tzinfo=timezone.utc)
    pool_file = switch_account.pool_path_for(root)
    pool = switch_account.load_pool(pool_file)
    pool["accounts"][1]["status"] = "cooldown"
    pool["accounts"][1]["cooldown_until"] = (now + timedelta(hours=2, minutes=30)).isoformat()
    switch_account.save_pool(pool_file, pool)

    rc = switch_account.cmd_status(root, now=now)
    assert rc == 0
    out = capsys.readouterr().out
    assert "acc_01" in out
    assert "acc_02" in out
    assert "2h 30m 00s" in out


def test_init_creates_profile_and_launches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _setup_temp_project(tmp_path)
    switch_account.cmd_setup_pool(root)
    mock_launch = MagicMock()
    monkeypatch.setattr(switch_account, "launch_antigravity", mock_launch)

    rc = switch_account.main(["--root", str(root), "init", "acc_02"])
    assert rc == 0
    expected_dir = root / "_runtime" / "agent-profiles" / "acc_02"
    assert expected_dir.is_dir()
    mock_launch.assert_called_once_with("/fake/antigravity", expected_dir, root.resolve())


def test_next_blocks_when_antigravity_running(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _setup_temp_project(tmp_path)
    switch_account.cmd_setup_pool(root)
    monkeypatch.setattr(switch_account, "is_antigravity_running", lambda _bin: True)
    mock_launch = MagicMock()
    monkeypatch.setattr(switch_account, "launch_antigravity", mock_launch)

    rc = switch_account.main(["--root", str(root), "next", "--cooldown", "4"])
    assert rc == 1
    mock_launch.assert_not_called()


def test_next_rotates_and_respects_force_check_skip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _setup_temp_project(tmp_path)
    switch_account.cmd_setup_pool(root)
    monkeypatch.setattr(switch_account, "is_antigravity_running", lambda _bin: True)
    mock_launch = MagicMock()
    monkeypatch.setattr(switch_account, "launch_antigravity", mock_launch)

    now = datetime(2026, 12, 23, 12, 0, 0, tzinfo=timezone.utc)
    rc = switch_account.cmd_next(root, cooldown_hours=5.0, force_check_skip=True, now=now)
    assert rc == 0

    pool = switch_account.load_pool(switch_account.pool_path_for(root))
    assert pool["active_id"] == "acc_02"
    acc1 = next(a for a in pool["accounts"] if a["id"] == "acc_01")
    acc2 = next(a for a in pool["accounts"] if a["id"] == "acc_02")
    assert acc1["status"] == "cooldown"
    assert acc1["cooldown_until"] == (now + timedelta(hours=5)).isoformat()
    assert acc2["status"] == "active"
    mock_launch.assert_called_once()


def test_next_recycles_expired_cooldown_and_fails_when_all_cooling(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _setup_temp_project(tmp_path)
    switch_account.cmd_setup_pool(root)
    monkeypatch.setattr(switch_account, "is_antigravity_running", lambda _bin: False)
    monkeypatch.setattr(switch_account, "launch_antigravity", MagicMock())

    t0 = datetime(2026, 12, 23, 12, 0, 0, tzinfo=timezone.utc)
    # Rotate acc_01 -> acc_02 -> acc_03
    assert switch_account.cmd_next(root, cooldown_hours=2.0, now=t0) == 0
    assert switch_account.cmd_next(root, cooldown_hours=2.0, now=t0) == 0
    # All others on cooldown at t0 + 1h -> must fail
    assert switch_account.cmd_next(root, cooldown_hours=2.0, now=t0 + timedelta(hours=1)) == 1
    # At t0 + 3h -> acc_01 cooldown expired, should rotate back to acc_01
    assert switch_account.cmd_next(root, cooldown_hours=2.0, now=t0 + timedelta(hours=3)) == 0
    pool = switch_account.load_pool(switch_account.pool_path_for(root))
    assert pool["active_id"] == "acc_01"
