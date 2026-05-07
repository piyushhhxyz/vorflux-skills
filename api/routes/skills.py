"""Skill API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from api.indexer.index import SkillIndex
from api.models.skill import SearchResponse, Skill
from api.search.query_parser import parse_query
from api.search.scorer import SearchScorer

router = APIRouter(prefix="/api/skills", tags=["skills"])

# Reserved path segments that must never be captured by the /{skill_id:path}
# catch-all route. Add new fixed sub-routes here to keep them safe.
_RESERVED_PATHS: frozenset[str] = frozenset({"search", "refresh"})


def _get_index(request: Request) -> SkillIndex:
    """Retrieve the SkillIndex from app.state, or 503 if not ready."""
    index: SkillIndex | None = getattr(request.app.state, "index", None)
    if index is None:
        raise HTTPException(
            status_code=503,
            detail="Skill index is not available. The server may still be starting.",
        )
    return index


def _get_scorer(request: Request) -> SearchScorer:
    """Retrieve the SearchScorer from app.state, or 503 if not ready."""
    scorer: SearchScorer | None = getattr(request.app.state, "scorer", None)
    if scorer is None:
        raise HTTPException(
            status_code=503,
            detail="Search scorer is not available. The server may still be starting.",
        )
    return scorer


# ── List all skills ──────────────────────────────────────────────────
@router.get("", response_model=list[Skill])
def list_skills(
    platform: str | None = None,
    index: SkillIndex = Depends(_get_index),
) -> list[Skill]:
    skills = index.get_all()
    if platform is not None:
        skills = [s for s in skills if s.platform == platform]
    return skills


# ── Search skills (MUST be before /{skill_id:path}) ─────────────────
@router.get("/search", response_model=SearchResponse)
def search_skills(
    q: str,
    platform: str | None = None,
    limit: int = Query(default=10, ge=1, le=50),
    scorer: SearchScorer = Depends(_get_scorer),
) -> SearchResponse:
    if not q.strip():
        raise HTTPException(
            status_code=400,
            detail="Query parameter 'q' must not be empty",
        )

    parsed_query = parse_query(q)
    results = scorer.search(parsed_query)

    if platform is not None:
        results = [r for r in results if r.skill.platform == platform]

    total = len(results)
    return SearchResponse(query=q, total=total, results=results[:limit])


# ── Refresh the index without restarting ─────────────────────────────
@router.post("/refresh", response_model=dict)
def refresh_index(
    request: Request,
    index: SkillIndex = Depends(_get_index),
) -> dict:
    """Rebuild the skill index from disk and update the search scorer."""
    index.build()
    scorer = SearchScorer(index.get_skills())
    request.app.state.scorer = scorer
    count = len(index.get_skills())
    return {"status": "ok", "skills_indexed": count}


# ── Get single skill by id ──────────────────────────────────────────
# WARNING: This catch-all route MUST be the last route registered on this
# router. The _RESERVED_PATHS guard below prevents it from shadowing named
# sub-routes (e.g. /search, /refresh) even if FastAPI ordering were changed.
@router.get("/{skill_id:path}", response_model=Skill)
def get_skill(
    skill_id: str,
    index: SkillIndex = Depends(_get_index),
) -> Skill:
    # Guard: reject requests whose first segment is a reserved sub-route name.
    first_segment = skill_id.split("/", 1)[0]
    if first_segment in _RESERVED_PATHS:
        raise HTTPException(
            status_code=404,
            detail=f"Skill '{skill_id}' not found",
        )

    skill = index.get_by_id(skill_id)
    if skill is None:
        raise HTTPException(
            status_code=404,
            detail=f"Skill '{skill_id}' not found",
        )
    return skill
