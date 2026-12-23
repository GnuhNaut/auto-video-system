"""Unit tests for scripts/janitor.py using pytest tmp_path (never touches real repo)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import janitor  # noqa: E402


def _init_temp_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init"], cwd=str(tmp_path), check=True, capture_output=True)
    (tmp_path / "_sandbox").mkdir(parents=True, exist_ok=True)
    (tmp_path / "_sandbox" / ".gitkeep").write_text("", encoding="utf-8")
    (tmp_path / "_runtime" / "tmp").mkdir(parents=True, exist_ok=True)
    (tmp_path / "_runtime" / "tmp" / ".gitkeep").write_text("", encoding="utf-8")
    (tmp_path / "README.md").write_text("# temp repo\n", encoding="utf-8")
    return tmp_path


def test_clean_sandbox_preserves_gitkeep(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    (repo / "_sandbox" / "scratch.txt").write_text("temp", encoding="utf-8")
    nested = repo / "_sandbox" / "exp_01"
    nested.mkdir()
    (nested / "data.json").write_text("{}", encoding="utf-8")

    rc = janitor.main(["--root", str(repo), "--clean-sandbox"])
    assert rc == 0
    assert (repo / "_sandbox" / ".gitkeep").is_file()
    assert not (repo / "_sandbox" / "scratch.txt").exists()
    assert not nested.exists()


def test_clean_tmp_preserves_gitkeep(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    (repo / "_runtime" / "tmp" / "render_chunk.tmp").write_text("x", encoding="utf-8")
    sub = repo / "_runtime" / "tmp" / "job1"
    sub.mkdir()
    (sub / "a.wav").write_text("x", encoding="utf-8")

    rc = janitor.main(["--root", str(repo), "--clean-tmp"])
    assert rc == 0
    assert (repo / "_runtime" / "tmp" / ".gitkeep").is_file()
    assert not (repo / "_runtime" / "tmp" / "render_chunk.tmp").exists()
    assert not sub.exists()


def test_check_passes_on_clean_repo(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    rc = janitor.main(["--root", str(repo), "--check"])
    assert rc == 0


def test_check_fails_on_sandbox_leftover(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    (repo / "_sandbox" / "leftover.py").write_text("print(1)", encoding="utf-8")

    rc = janitor.main(["--root", str(repo), "--check"])
    assert rc == 1


def test_check_fails_on_stray_root_file_and_stray_test_file(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    (repo / "random_draft.txt").write_text("junk", encoding="utf-8")
    (repo / "02-research-vps").mkdir()
    (repo / "02-research-vps" / "test_quick.py").write_text("assert True", encoding="utf-8")

    is_clean, violations = janitor.run_check(repo)
    assert not is_clean
    joined = "\n".join(violations)
    assert "random_draft.txt" in joined
    assert "02-research-vps/test_quick.py" in joined


def test_check_allows_pytest_files_inside_tests_dir(tmp_path: Path) -> None:
    repo = _init_temp_repo(tmp_path)
    tests_dir = repo / "scripts" / "tests"
    tests_dir.mkdir(parents=True)
    (tests_dir / "test_sample.py").write_text("def test_ok(): assert True\n", encoding="utf-8")

    is_clean, violations = janitor.run_check(repo)
    assert is_clean, f"Unexpected violations: {violations}"
