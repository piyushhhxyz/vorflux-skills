"""Unit tests for api.indexer.skill_parser."""

import textwrap
from pathlib import Path

import pytest

from api.indexer.skill_parser import parse_skill_md


def _write_skill_md(tmp_path: Path, content: str) -> Path:
    """Write a SKILL.md file inside tmp_path and return its path."""
    skill_md = tmp_path / "SKILL.md"
    skill_md.write_text(textwrap.dedent(content))
    return skill_md


# ── well-formed SKILL.md with all fields ────────────────────────────

def test_parse_well_formed(tmp_path: Path) -> None:
    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        name: docker-setup
        description: Dockerize an application.
        version: 1.0.0
        license: MIT
        allowed-tools:
          - read
          - write
          - bash
        metadata:
          version: "1.0"
          tags: [docker, containers, devops]
        ---

        # docker-setup

        Full instructions here.
        """,
    )

    skill = parse_skill_md(skill_md, "agents")

    assert skill.id == "agents/docker-setup"
    assert skill.name == "docker-setup"
    assert skill.platform == "agents"
    assert skill.description == "Dockerize an application."
    assert skill.version == "1.0.0"
    assert skill.license == "MIT"
    assert skill.allowed_tools == ["read", "write", "bash"]
    assert skill.tags == ["docker", "containers", "devops"]
    assert "# docker-setup" in skill.instructions


# ── minimal SKILL.md (only name + description) ──────────────────────

def test_parse_minimal(tmp_path: Path) -> None:
    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        name: minimal-skill
        description: A minimal skill.
        ---

        Minimal body.
        """,
    )

    skill = parse_skill_md(skill_md, "claude")

    assert skill.id == "claude/minimal-skill"
    assert skill.name == "minimal-skill"
    assert skill.description == "A minimal skill."
    assert skill.version == ""
    assert skill.license is None
    assert skill.allowed_tools == []
    assert skill.tags == []
    assert skill.scripts == []
    assert skill.templates == []


# ── missing name raises ValueError ──────────────────────────────────

def test_missing_name_raises(tmp_path: Path) -> None:
    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        description: Has no name.
        ---

        Body text.
        """,
    )

    with pytest.raises(ValueError, match="name"):
        parse_skill_md(skill_md, "claude")


# ── missing description raises ValueError ───────────────────────────

def test_missing_description_raises(tmp_path: Path) -> None:
    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        name: no-desc
        ---

        Body text.
        """,
    )

    with pytest.raises(ValueError, match="description"):
        parse_skill_md(skill_md, "claude")


# ── allowed-tools normalization: comma-separated string ─────────────

def test_allowed_tools_comma_separated(tmp_path: Path) -> None:
    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        name: csv-skill
        description: Comma separated tools.
        allowed-tools: Read, Write, Bash
        ---

        Body.
        """,
    )

    skill = parse_skill_md(skill_md, "claude")

    assert skill.allowed_tools == ["read", "write", "bash"]


# ── allowed-tools normalization: YAML list ──────────────────────────

def test_allowed_tools_yaml_list(tmp_path: Path) -> None:
    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        name: list-skill
        description: YAML list tools.
        allowed-tools:
          - Read
          - Write
          - Bash
        ---

        Body.
        """,
    )

    skill = parse_skill_md(skill_md, "agents")

    assert skill.allowed_tools == ["read", "write", "bash"]


# ── scripts/ and templates/ file listing ────────────────────────────

def test_scripts_and_templates_listing(tmp_path: Path) -> None:
    # Create scripts and templates directories with files
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    (scripts_dir / "setup.sh").write_text("#!/bin/bash")
    (scripts_dir / "run.py").write_text("print('hi')")

    templates_dir = tmp_path / "templates"
    templates_dir.mkdir()
    (templates_dir / "base.html").write_text("<html></html>")

    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        name: listing-skill
        description: Has scripts and templates.
        ---

        Body.
        """,
    )

    skill = parse_skill_md(skill_md, "claude")

    assert sorted(skill.scripts) == ["run.py", "setup.sh"]
    assert skill.templates == ["base.html"]


# ── tags default to empty list when metadata absent ─────────────────

def test_tags_default_empty_when_no_metadata(tmp_path: Path) -> None:
    skill_md = _write_skill_md(
        tmp_path,
        """\
        ---
        name: no-meta
        description: No metadata section.
        ---

        Body.
        """,
    )

    skill = parse_skill_md(skill_md, "opencode")

    assert skill.tags == []
