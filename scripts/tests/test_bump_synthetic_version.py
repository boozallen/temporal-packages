# Copyright 2026 Booz Allen Hamilton Inc.
# SPDX-License-Identifier: Apache-2.0
"""Tests for scripts/bump_synthetic_version.py across repeated bumps.

Each test builds a throwaway git repo with a copy of the scripts, so the
real workspace is never read or written.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent
_GIT = shutil.which("git") or "git"

_CHANGELOG = """# Changelog

## [Unreleased]

## [1.0.0] - 2026-01-01

### Changed

- alpha: initial public release at 1.0.0
- beta: initial public release at 2.0.0
"""


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(  # noqa: S603
        [_GIT, *args],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return result.stdout


def _write_pyproject(path: Path, name: str, version: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'[project]\nname = "{name}"\nversion = "{version}"\n', encoding="utf-8")


def _set_package(repo: Path, package: str, version: str) -> None:
    _write_pyproject(repo / "packages" / package / "pyproject.toml", package, version)


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, str(repo / "scripts" / "bump_synthetic_version.py"), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "ascii", "PYTHONUTF8": "0"},
    )


def _bump_and_commit(repo: Path, message: str) -> None:
    result = _run(repo)
    assert result.returncode == 0, result.stderr
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _root_version(repo: Path) -> str:
    text = (repo / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version = "([^"]+)"', text, re.MULTILINE)
    assert match
    return match.group(1)


def _section(repo: Path, version: str) -> list[str]:
    """The bullet lines under the `## [version]` heading."""
    text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, f"no section for {version}"
    return [line for line in match.group(1).splitlines() if line.startswith("- ")]


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo at root 1.0.0 with alpha 1.0.0 and beta 2.0.0.

    `origin/main` points at this first commit, like a release that
    develop has moved past.
    """
    (tmp_path / "scripts").mkdir()
    for name in ("bump_synthetic_version.py", "bump_version.py"):
        shutil.copy(_SCRIPTS_DIR / name, tmp_path / "scripts" / name)
    _write_pyproject(tmp_path / "pyproject.toml", "workspace", "1.0.0")
    (tmp_path / "CHANGELOG.md").write_text(_CHANGELOG, encoding="utf-8")
    _set_package(tmp_path, "alpha", "1.0.0")
    _set_package(tmp_path, "beta", "2.0.0")

    _git(tmp_path, "init", "-q", "-b", "develop")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "initial release")
    _git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")
    return tmp_path


def test_three_bumps_each_list_only_their_own_changes(repo: Path) -> None:
    _set_package(repo, "alpha", "1.1.0")
    _git(repo, "commit", "-qam", "alpha 1.1.0")
    _bump_and_commit(repo, "root bump 1")
    assert _root_version(repo) == "1.1.0"
    assert _section(repo, "1.1.0") == ["- alpha: 1.0.0 to 1.1.0"]

    _set_package(repo, "beta", "2.0.1")
    _git(repo, "commit", "-qam", "beta 2.0.1")
    _bump_and_commit(repo, "root bump 2")
    assert _root_version(repo) == "1.1.1"
    assert _section(repo, "1.1.1") == ["- beta: 2.0.0 to 2.0.1"]

    _set_package(repo, "alpha", "2.0.0")
    _set_package(repo, "gamma", "0.1.0")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "alpha 2.0.0 and new gamma")
    _bump_and_commit(repo, "root bump 3")
    assert _root_version(repo) == "2.0.0"
    assert _section(repo, "2.0.0") == [
        "- alpha: 1.1.0 to 2.0.0",
        "- gamma: initial public release at 0.1.0",
    ]

    # Earlier sections are left as they were.
    assert _section(repo, "1.1.0") == ["- alpha: 1.0.0 to 1.1.0"]
    assert _section(repo, "1.1.1") == ["- beta: 2.0.0 to 2.0.1"]


def test_package_bumped_twice_between_root_bumps_shows_full_range(repo: Path) -> None:
    _set_package(repo, "alpha", "1.0.1")
    _git(repo, "commit", "-qam", "alpha 1.0.1")
    _bump_and_commit(repo, "root bump 1")

    _set_package(repo, "beta", "2.1.0")
    _git(repo, "commit", "-qam", "beta 2.1.0")
    _set_package(repo, "beta", "2.1.1")
    _git(repo, "commit", "-qam", "beta 2.1.1")
    _bump_and_commit(repo, "root bump 2")

    _set_package(repo, "alpha", "1.0.2")
    _git(repo, "commit", "-qam", "alpha 1.0.2")
    _bump_and_commit(repo, "root bump 3")

    assert _section(repo, "1.0.1") == ["- alpha: 1.0.0 to 1.0.1"]
    assert _section(repo, "1.1.0") == ["- beta: 2.0.0 to 2.1.1"]
    assert _section(repo, "1.1.1") == ["- alpha: 1.0.1 to 1.0.2"]


def test_no_changes_since_last_root_bump_is_a_no_op(repo: Path) -> None:
    _set_package(repo, "alpha", "1.1.0")
    _git(repo, "commit", "-qam", "alpha 1.1.0")
    _bump_and_commit(repo, "root bump 1")
    changelog_before = (repo / "CHANGELOG.md").read_text(encoding="utf-8")

    result = _run(repo)

    assert result.returncode == 0, result.stderr
    assert "nothing to bump" in result.stdout
    assert _root_version(repo) == "1.1.0"
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == changelog_before


def test_check_still_compares_against_origin_main(repo: Path) -> None:
    for version in ("1.1.0", "1.2.0", "1.3.0"):
        _set_package(repo, "alpha", version)
        _git(repo, "commit", "-qam", f"alpha {version}")
        _bump_and_commit(repo, f"root bump for alpha {version}")

    result = _run(repo, "--check")

    assert result.returncode == 0, result.stderr
    assert "alpha: 1.0.0 -> 1.3.0" in result.stdout
    assert "root: 1.0.0 -> 1.3.0 (ok)" in result.stdout


def test_explicit_base_overrides_last_root_bump(repo: Path) -> None:
    _set_package(repo, "alpha", "1.1.0")
    _git(repo, "commit", "-qam", "alpha 1.1.0")
    _bump_and_commit(repo, "root bump 1")
    _set_package(repo, "beta", "2.0.1")
    _git(repo, "commit", "-qam", "beta 2.0.1")

    result = _run(repo, "--base", "origin/main")

    assert result.returncode == 0, result.stderr
    assert _section(repo, "1.2.0") == ["- alpha: 1.0.0 to 1.1.0", "- beta: 2.0.0 to 2.0.1"]
