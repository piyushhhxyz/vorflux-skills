"""FastAPI application for the Vorflux Skills Search API."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request

from api.indexer import load_skills
from api.models import SearchResponse, SkillDocument
from api.search import SearchEngine


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load skills index on startup, store SearchEngine in app.state."""
    skills = load_skills(base_dir=os.environ.get("SKILLS_BASE_DIR", "."))
    app.state.search_engine = SearchEngine(skills)
    yield


app = FastAPI(
    title="Vorflux Skills Search API",
    description="Search and discover AI agent skills by keyword, tag, or platform.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/skills/search", response_model=SearchResponse)
async def search_skills(
    request: Request,
    q: str = Query(
        ...,
        min_length=1,
        description="Search query. Supports keywords, quoted phrases, tag:<value>, platform:<value> filters.",
    ),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of results to return."),
) -> SearchResponse:
    """Search skills by keyword with relevance scoring."""
    return request.app.state.search_engine.search(q, limit=limit)


@app.get("/api/skills", response_model=list[SkillDocument])
async def list_skills(request: Request) -> list[SkillDocument]:
    """List all indexed skills (unranked)."""
    return request.app.state.search_engine.skills
