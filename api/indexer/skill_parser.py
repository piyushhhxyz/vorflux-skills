"""Parse a single SKILL.md file into a Skill model."""

from pathlib import Path

import frontmatter

from api.models.skill import Skill


def parse_skill_md(skill_md_path: Path, platform: str) -> Skill:
    """Parse a SKILL.md file and return a populated Skill instance.

    Args:
        skill_md_path: Path to the SKILL.md file.
        platform: Platform name (e.g. "claude", "agents").

    Returns:
        A Skill instance populated from the frontmatter and body.

    Raises:
        ValueError: If required fields (name, description) are missing.
    """
    post = frontmatter.load(str(skill_md_path))

    # --- required fields ---
    name = post.get("name")
    if not name:
        raise ValueError(
            f"Missing required field 'name' in {skill_md_path}"
        )

    description = post.get("description")
    if not description:
        raise ValueError(
            f"Missing required field 'description' in {skill_md_path}"
        )

    # --- optional scalar fields ---
    version = str(post.get("version", ""))
    skill_license = post.get("license", None)

    # --- tags from metadata.tags ---
    metadata = post.get("metadata") or {}
    tags: list[str] = metadata.get("tags", []) if isinstance(metadata, dict) else []

    # --- allowed-tools normalization ---
    raw_tools = post.get("allowed-tools", [])
    if isinstance(raw_tools, str):
        # Comma-separated string: "Read, Write, Bash"
        allowed_tools = [t.strip().lower() for t in raw_tools.split(",") if t.strip()]
    elif isinstance(raw_tools, list):
        allowed_tools = [str(t).strip().lower() for t in raw_tools if str(t).strip()]
    else:
        allowed_tools = []

    # --- markdown body ---
    instructions = post.content

    # --- scripts and templates listing ---
    skill_dir = skill_md_path.parent

    scripts: list[str] = []
    scripts_dir = skill_dir / "scripts"
    if scripts_dir.is_dir():
        scripts = sorted(f.name for f in scripts_dir.iterdir() if f.is_file())

    templates: list[str] = []
    templates_dir = skill_dir / "templates"
    if templates_dir.is_dir():
        templates = sorted(f.name for f in templates_dir.iterdir() if f.is_file())

    # --- build id ---
    skill_id = f"{platform}/{name}"

    return Skill(
        id=skill_id,
        name=str(name),
        platform=platform,
        description=str(description),
        version=version,
        tags=tags,
        license=skill_license,
        allowed_tools=allowed_tools,
        instructions=instructions,
        scripts=scripts,
        templates=templates,
    )
