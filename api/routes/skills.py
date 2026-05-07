"""Skill API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query

from api.indexer.index import SkillIndex
from api.models.skill import SearchResponse, Skill
from api.search.query_parser import parse_query
from api.search.scorer import SearchScorer

router = APIRouter(prefix="/api/skills", tags=["skills"])

_index: SkillIndex | None = None
_scorer: SearchScorer | None = None


def set_dependencies(index: SkillIndex, scorer: SearchScorer) -> None:
    global _index, _scorer
    _index, _scorer = index, scorer


def get_index() -> SkillIndex:
    assert _index is not None, "SkillIndex not initialized"
    return _index


def get_scorer() -> SearchScorer:
    assert _scorer is not None, "SearchScorer not initialized"
    return _scorer


# ── List all skills ──────────────────────────────────────────────────
@router.get("", response_model=list[Skill])
def list_skills(
    platform: str | None = None,
    index: SkillIndex = Depends(get_index),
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
    scorer: SearchScorer = Depends(get_scorer),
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


# ── Get single skill by id ──────────────────────────────────────────
@router.get("/{skill_id:path}", response_model=Skill)
def get_skill(
    skill_id: str,
    index: SkillIndex = Depends(get_index),
) -> Skill:
    skill = index.get_by_id(skill_id)
    if skill is None:
        raise HTTPException(
            status_code=404,
            detail=f"Skill '{skill_id}' not found",
        )
    return skill
