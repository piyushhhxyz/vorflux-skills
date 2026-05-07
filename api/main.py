import logging
from pathlib import Path

from fastapi import FastAPI

from api.indexer.index import SkillIndex
from api.routes.skills import router as skills_router, set_dependencies
from api.search.scorer import SearchScorer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Vorflux Skills API",
    description="Search and discover AI agent skills across platforms",
    version="1.0.0",
)


@app.on_event("startup")
def startup() -> None:
    skills_root = Path(__file__).resolve().parent.parent
    index = SkillIndex(skills_root)
    index.build()
    scorer = SearchScorer(index.get_skills())
    set_dependencies(index, scorer)
    logger.info("Skill index built with %d skills", len(index.get_skills()))


app.include_router(skills_router)
