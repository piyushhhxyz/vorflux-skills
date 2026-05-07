"""Unit and integration tests for api.indexer."""

import logging
import os
from pathlib import Path

import pytest

from api.indexer import load_skills

# ---------------------------------------------------------------------------
# Fixtures: synthetic SKILL.md content
# ---------------------------------------------------------------------------

CLAUDE_SKILL_MD = """\
---
name: pdf
description: Generate PDF documents from templates.
version: 1.0.0
user-invocable: true
argument-hint: "[filename, template-name, or topic]"
allowed-tools: Read, Write, Bash
---

# PDF — Professional PDF Document Generator
"""

AGENTS_SKILL_MD = """\
---
name: api-docs
description: Generate API documentation from route files.
version: 1.0.0
license: MIT
allowed-tools:
  - read
  - write
  - bash
metadata:
  version: "1.0"
  tags: [api, openapi, swagger, documentation]
---

# api-docs — OpenAPI 3.1 Documentation Generator
"""

NO_TAGS_SKILL_MD = """\
---
name: simple-skill
description: A simple skill without tags.
version: 0.1.0
license: Apache-2.0
allowed-tools:
  - read
---

# Simple Skill
"""

MALFORMED_SKILL_MD = """\
---
name: bad-skill
description: [this is not valid: yaml: {{{{
version: !!!
---

body
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_skill(tmp_path: Path, platform: str, skill_name: str, content: str) -> Path:
    """Create a synthetic SKILL.md inside the expected directory layout."""
    skill_dir = tmp_path / f".{platform}" / "skills" / skill_name
    skill_dir.mkdir(parents=True, exist_ok=True)
    skill_file = skill_dir / "SKILL.md"
    skill_file.write_text(content, encoding="utf-8")
    return skill_file


# ---------------------------------------------------------------------------
# Tests: .claude-style SKILL.md
# ---------------------------------------------------------------------------

class TestClaudeStyleParsing:
    def test_parses_claude_skill(self, tmp_path: Path):
        _write_skill(tmp_path, "claude", "pdf", CLAUDE_SKILL_MD)

        skills = load_skills(str(tmp_path))

        assert len(skills) == 1
        s = skills[0]
        assert s.name == "pdf"
        assert s.version == "1.0.0"
        assert s.platform == "claude"
        assert s.user_invocable is True
        assert s.argument_hint == "[filename, template-name, or topic]"
        assert s.allowed_tools == ["Read", "Write", "Bash"]
        assert s.license is None
        assert s.tags == []

    def test_allowed_tools_string_split(self, tmp_path: Path):
        """allowed-tools as comma-separated string is split into a list."""
        _write_skill(tmp_path, "claude", "pdf", CLAUDE_SKILL_MD)
        skills = load_skills(str(tmp_path))
        assert skills[0].allowed_tools == ["Read", "Write", "Bash"]


# ---------------------------------------------------------------------------
# Tests: .agents/.gemini/.opencode-style SKILL.md
# ---------------------------------------------------------------------------

class TestAgentsStyleParsing:
    def test_parses_agents_skill(self, tmp_path: Path):
        _write_skill(tmp_path, "agents", "api-docs", AGENTS_SKILL_MD)

        skills = load_skills(str(tmp_path))

        assert len(skills) == 1
        s = skills[0]
        assert s.name == "api-docs"
        assert s.version == "1.0.0"
        assert s.platform == "agents"
        assert s.license == "MIT"
        assert s.allowed_tools == ["read", "write", "bash"]
        assert s.tags == ["api", "openapi", "swagger", "documentation"]
        assert s.user_invocable is None
        assert s.argument_hint is None

    def test_allowed_tools_yaml_list(self, tmp_path: Path):
        """allowed-tools as a YAML list is preserved as-is."""
        _write_skill(tmp_path, "agents", "api-docs", AGENTS_SKILL_MD)
        skills = load_skills(str(tmp_path))
        assert skills[0].allowed_tools == ["read", "write", "bash"]


# ---------------------------------------------------------------------------
# Tests: platform extraction
# ---------------------------------------------------------------------------

class TestPlatformExtraction:
    @pytest.mark.parametrize("platform", ["claude", "agents", "gemini", "opencode"])
    def test_platform_extracted_from_dotted_dir(self, tmp_path: Path, platform: str):
        _write_skill(tmp_path, platform, "my-skill", AGENTS_SKILL_MD)
        skills = load_skills(str(tmp_path))
        assert len(skills) == 1
        assert skills[0].platform == platform


# ---------------------------------------------------------------------------
# Tests: tags default to empty list
# ---------------------------------------------------------------------------

class TestTagsDefault:
    def test_tags_default_empty_when_absent(self, tmp_path: Path):
        _write_skill(tmp_path, "opencode", "simple", NO_TAGS_SKILL_MD)
        skills = load_skills(str(tmp_path))
        assert skills[0].tags == []

    def test_tags_default_empty_for_claude_style(self, tmp_path: Path):
        _write_skill(tmp_path, "claude", "pdf", CLAUDE_SKILL_MD)
        skills = load_skills(str(tmp_path))
        assert skills[0].tags == []


# ---------------------------------------------------------------------------
# Tests: malformed YAML
# ---------------------------------------------------------------------------

class TestMalformedYAML:
    def test_malformed_yaml_logs_warning_and_skips(self, tmp_path: Path, caplog):
        _write_skill(tmp_path, "agents", "bad", MALFORMED_SKILL_MD)

        with caplog.at_level(logging.WARNING):
            skills = load_skills(str(tmp_path))

        assert len(skills) == 0
        assert any("skipping" in rec.message.lower() or "failed" in rec.message.lower()
                    for rec in caplog.records)

    def test_malformed_does_not_crash_with_valid_sibling(self, tmp_path: Path, caplog):
        """A malformed SKILL.md does not prevent valid siblings from loading."""
        _write_skill(tmp_path, "agents", "bad", MALFORMED_SKILL_MD)
        _write_skill(tmp_path, "agents", "api-docs", AGENTS_SKILL_MD)

        with caplog.at_level(logging.WARNING):
            skills = load_skills(str(tmp_path))

        assert len(skills) == 1
        assert skills[0].name == "api-docs"


# ---------------------------------------------------------------------------
# Tests: file_path is relative
# ---------------------------------------------------------------------------

class TestFilePath:
    def test_file_path_is_relative(self, tmp_path: Path):
        _write_skill(tmp_path, "claude", "pdf", CLAUDE_SKILL_MD)
        skills = load_skills(str(tmp_path))
        expected = os.path.join(".claude", "skills", "pdf", "SKILL.md")
        assert skills[0].file_path == expected


# ---------------------------------------------------------------------------
# Integration test: load all skills from the actual repo
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestIntegrationRealRepo:
    def test_loads_all_13_skills(self):
        """Verify that load_skills finds all 13 SKILL.md files in the repo."""
        skills = load_skills(str(REPO_ROOT))

        assert len(skills) == 13, (
            f"Expected 13 skills, got {len(skills)}: "
            f"{[s.name for s in skills]}"
        )

    def test_all_platforms_present(self):
        skills = load_skills(str(REPO_ROOT))
        platforms = {s.platform for s in skills}
        assert platforms == {"claude", "agents", "gemini", "opencode"}

    def test_claude_skills_have_user_invocable(self):
        skills = load_skills(str(REPO_ROOT))
        claude_skills = [s for s in skills if s.platform == "claude"]
        assert len(claude_skills) == 4
        for s in claude_skills:
            assert s.user_invocable is not None

    def test_agents_skills_have_license(self):
        skills = load_skills(str(REPO_ROOT))
        agents_skills = [s for s in skills if s.platform == "agents"]
        assert len(agents_skills) == 3
        for s in agents_skills:
            assert s.license is not None

    def test_every_skill_has_required_fields(self):
        skills = load_skills(str(REPO_ROOT))
        for s in skills:
            assert s.name, f"Missing name in {s.file_path}"
            assert s.description, f"Missing description in {s.file_path}"
            assert s.version, f"Missing version in {s.file_path}"
            assert s.platform, f"Missing platform in {s.file_path}"
            assert s.file_path, f"Missing file_path"
