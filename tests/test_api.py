"""Integration tests for FastAPI endpoints using httpx AsyncClient."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from api.main import app, lifespan


# ---------------------------------------------------------------------------
# Fixture: ensure lifespan (skill loading) has run before requests
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def client():
    """Create an AsyncClient that properly triggers the app lifespan."""
    async with lifespan(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac


# ---------------------------------------------------------------------------
# Tests: GET /api/skills/search
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_pdf(client):
    """GET /api/skills/search?q=pdf returns 200 with matching results."""
    resp = await client.get("/api/skills/search", params={"q": "pdf"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert any("pdf" in r["skill"]["name"] for r in data["results"])


@pytest.mark.asyncio
async def test_search_docker(client):
    """GET /api/skills/search?q=docker returns docker-setup skill ranked high."""
    resp = await client.get("/api/skills/search", params={"q": "docker"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    # docker-setup should be the top result
    names = [r["skill"]["name"] for r in data["results"]]
    assert "docker-setup" in names
    assert data["results"][0]["skill"]["name"] == "docker-setup"


@pytest.mark.asyncio
async def test_search_nonexistent(client):
    """GET /api/skills/search?q=nonexistent returns 200 with empty results."""
    resp = await client.get("/api/skills/search", params={"q": "nonexistent"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["results"] == []


@pytest.mark.asyncio
async def test_search_missing_q_param(client):
    """GET /api/skills/search without q param returns 422 validation error."""
    resp = await client.get("/api/skills/search")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_search_tag_devops(client):
    """GET /api/skills/search?q=tag:devops returns filtered results."""
    resp = await client.get("/api/skills/search", params={"q": "tag:devops"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    for r in data["results"]:
        tags_lower = [t.lower() for t in r["skill"]["tags"]]
        assert "devops" in tags_lower


@pytest.mark.asyncio
async def test_search_with_limit(client):
    """GET /api/skills/search?q=pdf&limit=1 returns at most 1 result."""
    resp = await client.get("/api/skills/search", params={"q": "pdf", "limit": 1})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["results"]) <= 1


# ---------------------------------------------------------------------------
# Tests: GET /api/skills
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_all_skills(client):
    """GET /api/skills returns all 13 skills."""
    resp = await client.get("/api/skills")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 13
