import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from api.indexer.index import SkillIndex
from api.search.scorer import SearchScorer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Build the skill index on startup and store it in app.state."""
    skills_root = Path(
        os.environ.get("SKILLS_ROOT", str(Path(__file__).resolve().parent.parent))
    )
    index = SkillIndex(skills_root)
    index.build()
    scorer = SearchScorer(index.get_skills())

    application.state.index = index
    application.state.scorer = scorer

    logger.info("Skill index built with %d skills", len(index.get_skills()))
    yield


app = FastAPI(
    title="Vorflux Skills API",
    description="Search and discover AI agent skills across platforms",
    version="1.0.0",
    lifespan=lifespan,
)

# Import and include the router after app is created
from api.routes.skills import router as skills_router  # noqa: E402

app.include_router(skills_router)
