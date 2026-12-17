# Copyright 2026 Booz Allen Hamilton Inc.
# SPDX-License-Identifier: Apache-2.0
"""Every foundry_* name the docs and code mention exists in the workspace or its dependencies."""

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CHECKED = (
    "*.md",
    "docs/foundry/**/*.md",
    "packages/*/*.md",
    "packages/*/src/**/*.py",
    "packages/*/tests/**/*.py",
    "packages/*/tests/**/*.md",
    "scripts/*.py",
)
_NOT_CHECKED = ("docs/foundry/internal/",)
_NAME = re.compile(r"\bfoundry_[a-z_]+\b(?!\.(?:db|json|log|sqlite)\b)")
_DEFINITION = re.compile(r"^\s*(?:def|class)\s+(foundry_[a-z_]+)|^(foundry_[a-z_]+)\s*=", re.MULTILINE)
_DEPENDENCY = re.compile(r'"(foundry-[a-z-]+)\s*[=<>~!@;\[ ]')


def _checked_files() -> list[Path]:
    files = {path for pattern in _CHECKED for path in _REPO_ROOT.glob(pattern) if path.is_file()}
    return sorted(path for path in files if not path.relative_to(_REPO_ROOT).as_posix().startswith(_NOT_CHECKED))


def _known_names() -> set[str]:
    known = {src.name for src in _REPO_ROOT.glob("packages/*/src/foundry_*") if src.is_dir()}
    for manifest in _REPO_ROOT.glob("packages/*/pyproject.toml"):
        known |= {dist.replace("-", "_") for dist in _DEPENDENCY.findall(manifest.read_text(encoding="utf-8"))}
    for source in _REPO_ROOT.glob("packages/*/src/**/*.py"):
        for match in _DEFINITION.finditer(source.read_text(encoding="utf-8")):
            known.add(match.group(1) or match.group(2))
    return known


def test_every_foundry_name_in_the_docs_and_code_exists():
    known = _known_names()
    unknown = sorted(
        f"{path.relative_to(_REPO_ROOT).as_posix()}:{number}: {name}"
        for path in _checked_files()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        for name in _NAME.findall(line)
        if name not in known
    )
    assert unknown == []
