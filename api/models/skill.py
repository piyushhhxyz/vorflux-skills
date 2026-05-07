from pydantic import BaseModel


class Skill(BaseModel):
    id: str                          # "{platform}/{skill_name}" e.g. "claude/pdf"
    name: str                        # from frontmatter "name"
    platform: str                    # "claude", "agents", "opencode", "gemini"
    description: str                 # from frontmatter "description"
    version: str                     # from frontmatter "version"
    tags: list[str]                  # from frontmatter metadata.tags, default []
    license: str | None              # from frontmatter "license", None for .claude
    allowed_tools: list[str]         # from frontmatter "allowed-tools"
    instructions: str                # full markdown body (below frontmatter)
    scripts: list[str]               # relative paths to scripts in skill dir
    templates: list[str]             # relative paths to templates in skill dir


class SearchResult(BaseModel):
    skill: Skill
    score: float                     # relevance score (0.0 - 1.0 normalized)
    matched_fields: list[str]        # which fields matched


class SearchResponse(BaseModel):
    query: str
    total: int
    results: list[SearchResult]
