"""In-memory skill index built from on-disk SKILL.md files."""

import logging
from pathlib import Path

from api.indexer.skill_parser import parse_skill_md
from api.models.skill import Skill

logger = logging.getLogger(__name__)

PLATFORM_DIRS = [".claude", ".agents", ".opencode", ".gemini"]


class SkillIndex:
    """Build and hold an in-memory index of all skills."""

    def __init__(self, skills_root: Path) -> None:
        self._skills_root = skills_root
        self._skills: dict[str, Skill] = {}

    def build(self) -> None:
        """Scan platform directories and index every SKILL.md found."""
        self._skills.clear()

        for platform_dir_name in PLATFORM_DIRS:
            platform_path = self._skills_root / platform_dir_name / "skills"
            if not platform_path.is_dir():
                continue

            platform = platform_dir_name.lstrip(".")

            for skill_dir in sorted(platform_path.iterdir()):
                skill_md = skill_dir / "SKILL.md"
                if not skill_md.is_file():
                    continue

                try:
                    skill = parse_skill_md(skill_md, platform)
                    self._skills[skill.id] = skill
                except Exception:
                    logger.warning(
                        "Failed to parse %s, skipping", skill_md, exc_info=True
                    )

    def get_all(self) -> list[Skill]:
        """Return all skills sorted by id."""
        return sorted(self._skills.values(), key=lambda s: s.id)

    def get_by_id(self, skill_id: str) -> Skill | None:
        """Return a single skill by its id, or None if not found."""
        return self._skills.get(skill_id)

    def get_skills(self) -> dict[str, Skill]:
        """Return the internal skills dict (used by the scorer)."""
        return self._skills
