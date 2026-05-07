"""Integration tests for the skill API routes."""

import os
import textwrap
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.indexer.index import SkillIndex
from api.main import app


def _create_skill(base: Path, platform_dir: str, skill_name: str, content: str) -> None:
    """Create a .platform/skills/skill_name/SKILL.md file."""
    skill_dir = base / platform_dir / "skills" / skill_name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(textwrap.dedent(content))


CLAUDE_PDF_MD = """\
---
name: pdf
description: Generate PDF documents from markdown content
version: 1.0.0
metadata:
  tags:
    - pdf
    - markdown
    - document
---

# PDF Generation

Use this skill to convert markdown content into well-formatted PDF documents.
"""

AGENTS_DOCKER_MD = """\
---
name: docker-setup
description: Set up Docker containers for development environments
version: 2.0.0
metadata:
  tags:
    - docker
    - containers
    - devops
---

# Docker Setup

Use this skill to create and manage Docker containers for local development.
"""

OPENCODE_GIT_MD = """\
---
name: git-commit
description: Create well-formatted git commit messages
version: 1.0.0
metadata:
  tags:
    - git
    - commit
    - version-control
---

# Git Commit

Use this skill to generate conventional commit messages for your changes.
"""


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Build an index from temp skills via SKILLS_ROOT env var, yield TestClient."""
    _create_skill(tmp_path, ".claude", "pdf", CLAUDE_PDF_MD)
    _create_skill(tmp_path, ".agents", "docker-setup", AGENTS_DOCKER_MD)
    _create_skill(tmp_path, ".opencode", "git-commit", OPENCODE_GIT_MD)

    # Point the lifespan to our temp directory
    monkeypatch.setenv("SKILLS_ROOT", str(tmp_path))

    with TestClient(app) as tc:
        yield tc


# ── GET /api/skills ──────────────────────────────────────────────────

class TestListSkills:
    def test_returns_all_skills(self, client: TestClient) -> None:
        resp = client.get("/api/skills")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3
        ids = {s["id"] for s in data}
        assert ids == {"claude/pdf", "agents/docker-setup", "opencode/git-commit"}

    def test_filter_by_platform(self, client: TestClient) -> None:
        resp = client.get("/api/skills", params={"platform": "claude"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["id"] == "claude/pdf"


# ── GET /api/skills/search ───────────────────────────────────────────

class TestSearchSkills:
    def test_search_returns_results(self, client: TestClient) -> None:
        resp = client.get("/api/skills/search", params={"q": "docker"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["query"] == "docker"
        assert body["total"] >= 1
        assert len(body["results"]) >= 1
        # Each result has score and matched_fields
        first = body["results"][0]
        assert "score" in first
        assert "matched_fields" in first
        assert first["skill"]["id"] == "agents/docker-setup"

    def test_search_filter_by_platform(self, client: TestClient) -> None:
        resp = client.get(
            "/api/skills/search", params={"q": "docker", "platform": "agents"}
        )
        assert resp.status_code == 200
        body = resp.json()
        for result in body["results"]:
            assert result["skill"]["platform"] == "agents"

    def test_search_respects_limit(self, client: TestClient) -> None:
        resp = client.get(
            "/api/skills/search", params={"q": "docker", "limit": 1}
        )
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["results"]) <= 1

    def test_search_missing_q_returns_422(self, client: TestClient) -> None:
        resp = client.get("/api/skills/search")
        assert resp.status_code == 422

    def test_search_empty_q_returns_400(self, client: TestClient) -> None:
        resp = client.get("/api/skills/search", params={"q": ""})
        assert resp.status_code == 400
        assert "must not be empty" in resp.json()["detail"]

    def test_search_nonexistent_returns_empty(self, client: TestClient) -> None:
        resp = client.get("/api/skills/search", params={"q": "nonexistent"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 0
        assert body["results"] == []

    def test_search_limit_zero_returns_422(self, client: TestClient) -> None:
        resp = client.get(
            "/api/skills/search", params={"q": "docker", "limit": 0}
        )
        assert resp.status_code == 422

    def test_search_limit_over_max_returns_422(self, client: TestClient) -> None:
        resp = client.get(
            "/api/skills/search", params={"q": "docker", "limit": 51}
        )
        assert resp.status_code == 422


# ── GET /api/skills/{skill_id:path} ─────────────────────────────────

class TestGetSkill:
    def test_get_existing_skill(self, client: TestClient) -> None:
        resp = client.get("/api/skills/claude/pdf")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == "claude/pdf"
        assert data["name"] == "pdf"
        assert data["platform"] == "claude"

    def test_get_nonexistent_skill_returns_404(self, client: TestClient) -> None:
        resp = client.get("/api/skills/nonexistent/skill")
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"]


# ── POST /api/skills/refresh ────────────────────────────────────────

class TestRefreshIndex:
    def test_refresh_returns_ok(self, client: TestClient) -> None:
        resp = client.post("/api/skills/refresh")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["skills_indexed"] == 3

    def test_refresh_updates_index(self, client: TestClient) -> None:
        """After adding a new skill on disk and refreshing, it appears."""
        # Read the skills_root from the environment (set by the fixture)
        skills_root = Path(os.environ["SKILLS_ROOT"])

        # Add a new skill
        _create_skill(skills_root, ".claude", "new-skill", """\
---
name: new-skill
description: A freshly added skill.
version: 1.0.0
---

# New Skill

Instructions for the new skill.
""")

        # Refresh the index
        resp = client.post("/api/skills/refresh")
        assert resp.status_code == 200
        assert resp.json()["skills_indexed"] == 4

        # Verify the new skill is accessible
        resp = client.get("/api/skills/claude/new-skill")
        assert resp.status_code == 200
        assert resp.json()["name"] == "new-skill"


# ── Route ordering guard ────────────────────────────────────────────

class TestRouteGuard:
    def test_reserved_path_search_not_captured_by_catch_all(self, client: TestClient) -> None:
        """The /search route is not captured by /{skill_id:path}."""
        resp = client.get("/api/skills/search", params={"q": "docker"})
        assert resp.status_code == 200
        assert "results" in resp.json()

    def test_reserved_path_refresh_not_captured_by_catch_all(self, client: TestClient) -> None:
        """The /refresh route is not captured by /{skill_id:path}."""
        resp = client.post("/api/skills/refresh")
        assert resp.status_code == 200


# ── 503 when dependencies not initialized ────────────────────────────

class TestServiceUnavailable:
    def test_503_when_index_not_initialized(self) -> None:
        """Endpoints return 503 when app.state has no index/scorer."""
        # Create a fresh app without lifespan initialization
        from fastapi import FastAPI as _FastAPI
        from api.routes.skills import router

        bare_app = _FastAPI()
        bare_app.include_router(router)

        with TestClient(bare_app, raise_server_exceptions=False) as tc:
            resp = tc.get("/api/skills")
            assert resp.status_code == 503
            assert "not available" in resp.json()["detail"]

    def test_503_on_search_when_scorer_not_initialized(self) -> None:
        """Search returns 503 when scorer is not initialized."""
        from fastapi import FastAPI as _FastAPI
        from api.routes.skills import router

        bare_app = _FastAPI()
        bare_app.include_router(router)

        with TestClient(bare_app, raise_server_exceptions=False) as tc:
            resp = tc.get("/api/skills/search", params={"q": "test"})
            assert resp.status_code == 503
