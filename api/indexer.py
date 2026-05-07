"""Filesystem scanner and YAML frontmatter parser for SKILL.md files."""

import logging
import os
from pathlib import Path

import yaml

from api.models import SkillDocument

logger = logging.getLogger(__name__)


def _parse_frontmatter(content: str) -> dict | None:
    """Extract and parse YAML frontmatter from a SKILL.md file.

    Frontmatter is the content between the first and second ``---`` lines.
    The opening ``---`` must be on the very first line (line 0) to avoid
    misinterpreting horizontal rules in the Markdown body as frontmatter.

    Returns the parsed dict, or None if no valid frontmatter is found.
    """
    lines = content.split("\n")

    # The opening delimiter must be on line 0
    if not lines or lines[0].strip() != "---":
        return None

    # Find the closing delimiter (starting from line 1)
    closing_index: int | None = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            closing_index = i
            break

    if closing_index is None:
        return None

    yaml_block = "\n".join(lines[1:closing_index])
    return yaml.safe_load(yaml_block)


def _normalize_allowed_tools(raw: object) -> list[str]:
    """Normalize allowed-tools to a list of strings.

    Handles both:
    - Comma-separated string:  ``"Read, Write, Bash"``
    - YAML list:               ``["read", "write", "bash"]``
    """
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(item) for item in raw]
    if isinstance(raw, str):
        return [part.strip() for part in raw.split(",") if part.strip()]
    return []


def _normalize_argument_hint(raw: object) -> str | None:
    """Normalize argument-hint to a string.

    YAML may parse ``[filename, template-name, or topic]`` as a list.
    Join list items with ", " to produce a single string.
    """
    if raw is None:
        return None
    if isinstance(raw, list):
        return ", ".join(str(item) for item in raw)
    return str(raw)


def _extract_platform(skill_path: Path, base: Path) -> str:
    """Derive the platform name from the top-level dotted directory.

    E.g. ``base/.claude/skills/pdf/SKILL.md`` → ``"claude"``
    """
    rel = skill_path.relative_to(base)
    # First component is the dotted directory, e.g. ".claude"
    top_dir = rel.parts[0]
    return top_dir.lstrip(".")


def load_skills(base_dir: str = ".") -> list[SkillDocument]:
    """Scan *base_dir* for SKILL.md files and return parsed SkillDocuments.

    The expected layout is::

        <base_dir>/.<platform>/skills/<skill-name>/SKILL.md

    Any file that fails to parse is logged as a warning and skipped.
    """
    base = Path(base_dir).resolve()
    skills: list[SkillDocument] = []

    # Find dot-prefixed directories, then look for skills/*/SKILL.md within each
    dot_dirs = sorted(p for p in base.iterdir() if p.is_dir() and p.name.startswith("."))
    skill_paths: list[Path] = []
    for dot_dir in dot_dirs:
        skill_paths.extend(sorted(dot_dir.glob("skills/*/SKILL.md")))

    for skill_path in skill_paths:
        try:
            content = skill_path.read_text(encoding="utf-8")
            fm = _parse_frontmatter(content)
            if fm is None:
                logger.warning("No valid frontmatter in %s — skipping", skill_path)
                continue

            platform = _extract_platform(skill_path, base)

            # Extract nested metadata.tags (agents/gemini/opencode style)
            metadata = fm.get("metadata") or {}
            tags: list[str] = metadata.get("tags", []) if isinstance(metadata, dict) else []

            doc = SkillDocument(
                name=fm["name"],
                description=fm["description"],
                version=fm["version"],
                platform=platform,
                tags=tags,
                allowed_tools=_normalize_allowed_tools(fm.get("allowed-tools")),
                user_invocable=fm.get("user-invocable"),
                argument_hint=_normalize_argument_hint(fm.get("argument-hint")),
                license=fm.get("license"),
                file_path=os.path.relpath(skill_path, base),
            )
            skills.append(doc)
        except Exception:
            logger.warning("Failed to parse %s — skipping", skill_path, exc_info=True)

    return skills
