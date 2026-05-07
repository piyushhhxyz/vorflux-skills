"""Unit tests for api.indexer.index.SkillIndex."""

import logging
import textwrap
from pathlib import Path

import pytest

from api.indexer.index import SkillIndex


def _create_skill(base: Path, platform_dir: str, skill_name: str, content: str) -> None:
    """Create a .platform/skills/skill_name/SKILL.md file."""
    skill_dir = base / platform_dir / "skills" / skill_name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(textwrap.dedent(content))


def _sample_skill_md(name: str, description: str = "A sample skill.") -> str:
    return f"""\
---
name: {name}
description: {description}
version: 1.0.0
---

# {name}

Instructions for {name}.
"""


# ── build() discovers skills across platform directories ─────────────

def test_build_discovers_skills(tmp_path: Path) -> None:
    _create_skill(tmp_path, ".claude", "pdf", _sample_skill_md("pdf"))
    _create_skill(tmp_path, ".agents", "docker-setup", _sample_skill_md("docker-setup"))
    _create_skill(tmp_path, ".opencode", "git-commit", _sample_skill_md("git-commit"))

    index = SkillIndex(tmp_path)
    index.build()

    skills = index.get_skills()
    assert len(skills) == 3
    assert "claude/pdf" in skills
    assert "agents/docker-setup" in skills
    assert "opencode/git-commit" in skills


# ── get_all() returns skills sorted by id ───────────────────────────

def test_get_all_sorted(tmp_path: Path) -> None:
    _create_skill(tmp_path, ".opencode", "zebra", _sample_skill_md("zebra"))
    _create_skill(tmp_path, ".claude", "alpha", _sample_skill_md("alpha"))
    _create_skill(tmp_path, ".agents", "middle", _sample_skill_md("middle"))

    index = SkillIndex(tmp_path)
    index.build()

    all_skills = index.get_all()
    ids = [s.id for s in all_skills]
    assert ids == sorted(ids)


# ── get_by_id() returns the correct skill ───────────────────────────

def test_get_by_id_found(tmp_path: Path) -> None:
    _create_skill(tmp_path, ".claude", "pdf", _sample_skill_md("pdf", "Generate PDFs"))

    index = SkillIndex(tmp_path)
    index.build()

    skill = index.get_by_id("claude/pdf")
    assert skill is not None
    assert skill.name == "pdf"
    assert skill.description == "Generate PDFs"


# ── get_by_id() returns None for nonexistent id ─────────────────────

def test_get_by_id_not_found(tmp_path: Path) -> None:
    _create_skill(tmp_path, ".claude", "pdf", _sample_skill_md("pdf"))

    index = SkillIndex(tmp_path)
    index.build()

    assert index.get_by_id("claude/nonexistent") is None


# ── build() logs warning and continues for malformed SKILL.md ───────

def test_build_warns_on_malformed(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    # Good skill
    _create_skill(tmp_path, ".claude", "good", _sample_skill_md("good"))

    # Malformed skill — missing name and description
    malformed_content = """\
---
version: 1.0.0
---

No name or description.
"""
    _create_skill(tmp_path, ".claude", "bad", malformed_content)

    index = SkillIndex(tmp_path)

    with caplog.at_level(logging.WARNING, logger="api.indexer.index"):
        index.build()

    # The good skill should be present, bad skill skipped
    assert len(index.get_skills()) == 1
    assert "claude/good" in index.get_skills()

    # A warning should have been logged
    assert any("Failed to parse" in record.message for record in caplog.records)
