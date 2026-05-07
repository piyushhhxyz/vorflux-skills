"""Pydantic data models for the Vorflux Skills Search API."""

from pydantic import BaseModel


class SkillDocument(BaseModel):
    """A single skill parsed from a SKILL.md manifest."""

    name: str
    description: str
    version: str
    platform: str
    tags: list[str] = []
    allowed_tools: list[str] = []
    user_invocable: bool | None = None
    argument_hint: str | None = None
    license: str | None = None
    file_path: str = ""


class SearchResult(BaseModel):
    """A single search result with relevance score."""

    skill: SkillDocument
    score: float
    matched_fields: list[str]


class SearchResponse(BaseModel):
    """Response from the search endpoint."""

    query: str
    total: int
    results: list[SearchResult]
