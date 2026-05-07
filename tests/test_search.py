"""Unit tests for api.search.SearchEngine."""

import pytest

from api.models import SkillDocument
from api.search import SearchEngine


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_skill(
    name: str = "pdf",
    description: str = "Generate PDF documents from templates.",
    tags: list[str] | None = None,
    platform: str = "claude",
) -> SkillDocument:
    return SkillDocument(
        name=name,
        description=description,
        version="1.0.0",
        platform=platform,
        tags=tags if tags is not None else [],
        allowed_tools=["Read", "Write"],
        user_invocable=True,
        argument_hint="topic",
        license=None,
        file_path=f".{platform}/skills/{name}/SKILL.md",
    )


# ---------------------------------------------------------------------------
# Fixture: synthetic corpus of 5 skills
# ---------------------------------------------------------------------------

@pytest.fixture
def corpus() -> list[SkillDocument]:
    return [
        _make_skill(
            name="pdf",
            description="Generate PDF documents from templates.",
            tags=["pdf", "export", "report"],
            platform="claude",
        ),
        _make_skill(
            name="docker-setup",
            description="Set up Docker containers for deployment.",
            tags=["docker", "containers", "devops"],
            platform="agents",
        ),
        _make_skill(
            name="test-gen",
            description="Generate unit tests and integration tests.",
            tags=["testing", "pytest", "jest"],
            platform="opencode",
        ),
        _make_skill(
            name="ci-cd",
            description="Set up CI/CD pipelines with GitHub Actions.",
            tags=["ci-cd", "github-actions", "devops", "automation"],
            platform="gemini",
        ),
        _make_skill(
            name="api-docs",
            description="Generate API documentation from route files.",
            tags=["api", "openapi", "swagger", "documentation"],
            platform="agents",
        ),
    ]


@pytest.fixture
def engine(corpus: list[SkillDocument]) -> SearchEngine:
    return SearchEngine(corpus)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestKeywordSearch:
    def test_keyword_matching_skill_name_returns_first(self, engine: SearchEngine):
        """Searching for 'pdf' should return the pdf skill as the top result."""
        resp = engine.search("pdf")
        assert resp.total >= 1
        assert resp.results[0].skill.name == "pdf"

    def test_keyword_docker_returns_docker_setup_first(self, engine: SearchEngine):
        """Searching for 'docker' should return docker-setup as the top result."""
        resp = engine.search("docker")
        assert resp.total >= 1
        assert resp.results[0].skill.name == "docker-setup"


class TestPlatformFilter:
    def test_platform_filter_returns_only_matching_platform(self, engine: SearchEngine):
        """platform:agents should return only skills on the agents platform."""
        resp = engine.search("platform:agents")
        assert resp.total >= 1
        for r in resp.results:
            assert r.skill.platform == "agents"

    def test_platform_filter_agents_returns_two_skills(self, engine: SearchEngine):
        """There are 2 agents skills in the corpus."""
        resp = engine.search("platform:agents")
        assert resp.total == 2


class TestTagFilter:
    def test_tag_filter_returns_only_matching_tags(self, engine: SearchEngine):
        """tag:devops should return only skills that have the 'devops' tag."""
        resp = engine.search("tag:devops")
        assert resp.total >= 1
        for r in resp.results:
            assert "devops" in [t.lower() for t in r.skill.tags]

    def test_tag_devops_returns_docker_and_cicd(self, engine: SearchEngine):
        """Both docker-setup and ci-cd have the devops tag."""
        resp = engine.search("tag:devops")
        names = {r.skill.name for r in resp.results}
        assert names == {"docker-setup", "ci-cd"}


class TestCombinedFilters:
    def test_keyword_plus_tag_filter_narrows_results(self, engine: SearchEngine):
        """'generate tag:testing' should return only test-gen (has 'testing' tag + 'generate' in desc)."""
        resp = engine.search("generate tag:testing")
        assert resp.total == 1
        assert resp.results[0].skill.name == "test-gen"

    def test_keyword_plus_platform_filter(self, engine: SearchEngine):
        """'generate platform:claude' should return only the claude skill matching 'generate'."""
        resp = engine.search("generate platform:claude")
        assert resp.total >= 1
        for r in resp.results:
            assert r.skill.platform == "claude"


class TestPhraseMatching:
    def test_quoted_phrase_boosts_matching_description(self, engine: SearchEngine):
        """A quoted phrase that matches a description substring should boost score."""
        resp_phrase = engine.search('"unit tests"')
        assert resp_phrase.total >= 1
        # test-gen description contains "unit tests"
        assert resp_phrase.results[0].skill.name == "test-gen"

    def test_phrase_not_matching_description_no_bonus(self, engine: SearchEngine):
        """A phrase that doesn't appear as substring shouldn't get phrase bonus."""
        resp = engine.search('"xylophone concerto"')
        assert resp.total == 0


class TestEmptyResults:
    def test_no_matches_returns_empty(self, engine: SearchEngine):
        """Searching for a completely unrelated term returns zero results."""
        resp = engine.search("xylophone")
        assert resp.total == 0
        assert resp.results == []

    def test_nonexistent_platform_returns_empty(self, engine: SearchEngine):
        resp = engine.search("platform:nonexistent")
        assert resp.total == 0
        assert resp.results == []


class TestFilterOnlyQuery:
    def test_filter_only_returns_all_matching_with_score_one(self, engine: SearchEngine):
        """A query with only filters (no keywords/phrases) returns all matching skills with score=1.0."""
        resp = engine.search("tag:devops")
        assert resp.total >= 1
        for r in resp.results:
            assert r.score == pytest.approx(1.0)

    def test_platform_only_returns_all_matching_with_score_one(self, engine: SearchEngine):
        resp = engine.search("platform:gemini")
        assert resp.total == 1
        assert resp.results[0].score == pytest.approx(1.0)
        assert resp.results[0].skill.name == "ci-cd"


class TestLimit:
    def test_limit_caps_results(self, engine: SearchEngine):
        """Limit parameter should cap the number of returned results."""
        resp = engine.search("generate", limit=1)
        assert len(resp.results) <= 1
        # But total should reflect all matches (before limit)
        assert resp.total >= 1

    def test_limit_does_not_affect_total(self, engine: SearchEngine):
        resp_full = engine.search("generate", limit=100)
        resp_limited = engine.search("generate", limit=1)
        assert resp_limited.total == resp_full.total


class TestScoreNormalization:
    def test_top_result_always_has_score_one(self, engine: SearchEngine):
        """After normalization the top result must have score == 1.0."""
        resp = engine.search("docker")
        assert resp.total >= 1
        assert resp.results[0].score == pytest.approx(1.0)

    def test_lower_results_have_score_le_one(self, engine: SearchEngine):
        resp = engine.search("generate")
        for r in resp.results:
            assert r.score <= 1.0 + 1e-9

    def test_multiple_results_are_descending(self, engine: SearchEngine):
        resp = engine.search("generate")
        scores = [r.score for r in resp.results]
        assert scores == sorted(scores, reverse=True)
