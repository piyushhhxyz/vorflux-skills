import pytest

from api.models.skill import Skill, SearchResult
from api.search.query_parser import ParsedQuery, parse_query
from api.search.scorer import SearchScorer


def _make_skill(
    id: str,
    name: str,
    tags: list[str],
    description: str,
    instructions: str,
    platform: str = "claude",
) -> Skill:
    return Skill(
        id=id,
        name=name,
        platform=platform,
        description=description,
        version="1.0.0",
        tags=tags,
        license=None,
        allowed_tools=[],
        instructions=instructions,
        scripts=[],
        templates=[],
    )


SKILL_1 = _make_skill(
    id="claude/docker-setup",
    name="docker-setup",
    tags=["docker", "containers"],
    description="Set up Docker containers for development",
    instructions="Step 1: Install Docker...",
)

SKILL_2 = _make_skill(
    id="claude/ci-cd",
    name="ci-cd",
    tags=["ci", "cd", "workflows"],
    description="Generate CI/CD workflow configurations",
    instructions="Step 1: Analyze project...",
)

SKILL_3 = _make_skill(
    id="claude/pdf",
    name="pdf",
    tags=["pdf", "documents"],
    description="Generate PDF documents from data",
    instructions="Step 1: Prepare data...",
)

TEST_SKILLS: dict[str, Skill] = {
    s.id: s for s in [SKILL_1, SKILL_2, SKILL_3]
}


@pytest.fixture
def scorer() -> SearchScorer:
    return SearchScorer(TEST_SKILLS)


class TestSearchScorer:
    def test_exact_name_top_result(self, scorer: SearchScorer):
        """Searching for a skill's exact name returns it as the top result with score 1.0."""
        query = parse_query("docker")
        results = scorer.search(query)
        assert len(results) > 0
        assert results[0].skill.id == "claude/docker-setup"
        assert results[0].score == 1.0

    def test_tag_search_ranks_higher(self, scorer: SearchScorer):
        """Searching for a tag returns skills with that tag ranked higher."""
        query = parse_query("containers")
        results = scorer.search(query)
        assert len(results) > 0
        assert results[0].skill.id == "claude/docker-setup"

    def test_keyword_in_multiple_fields_scores_higher(self, scorer: SearchScorer):
        """A keyword appearing in multiple fields scores higher than in one field."""
        # "docker" appears in name, tags, description, and instructions of skill 1
        # It should score higher than a keyword that only appears in one field
        query_multi = parse_query("docker")
        results_multi = scorer.search(query_multi)

        # "workflows" only appears in tags of skill 2
        query_single = parse_query("workflows")
        results_single = scorer.search(query_single)

        # Both should return results; the multi-field keyword match skill should
        # have a higher raw score conceptually. Here we verify both top results
        # are normalized to 1.0 (since they're each the top of their own search),
        # but the multi-field match should have more matched_fields.
        assert len(results_multi) > 0
        assert len(results_single) > 0
        assert len(results_multi[0].matched_fields) > len(results_single[0].matched_fields)

    def test_phrase_matching(self, scorer: SearchScorer):
        """Phrase matching works for quoted phrases in description."""
        query = parse_query('"pdf documents"')
        results = scorer.search(query)
        assert len(results) > 0
        # Skill 3 has "PDF documents" in its description
        assert results[0].skill.id == "claude/pdf"
        assert "description" in results[0].matched_fields

    def test_zero_match_excluded(self, scorer: SearchScorer):
        """Skills with zero matches are excluded from results."""
        query = parse_query("nonexistent_term_xyz")
        results = scorer.search(query)
        assert len(results) == 0

    def test_scores_normalized(self, scorer: SearchScorer):
        """Top result always has score 1.0."""
        # Use "pdf" which appears only in skill 3 (name + tags + description)
        # so IDF > 0 and multiple results can appear
        query = parse_query("pdf data")
        results = scorer.search(query)
        assert len(results) > 0
        assert results[0].score == 1.0
        # All other scores should be <= 1.0
        for r in results:
            assert 0.0 < r.score <= 1.0

    def test_matched_fields_correct(self, scorer: SearchScorer):
        """matched_fields correctly lists which fields matched."""
        query = parse_query("docker")
        results = scorer.search(query)
        top = results[0]
        assert top.skill.id == "claude/docker-setup"
        # "docker" appears in name, tags, description, and instructions
        assert "name" in top.matched_fields
        assert "tags" in top.matched_fields
        assert "description" in top.matched_fields
        assert "instructions" in top.matched_fields

    def test_empty_query_returns_empty(self, scorer: SearchScorer):
        """Empty query (no keywords, no phrases) returns empty results."""
        query = ParsedQuery(keywords=[], phrases=[])
        results = scorer.search(query)
        assert results == []

    def test_idf_never_negative(self, scorer: SearchScorer):
        """IDF values are floored at 0, never negative even for common terms."""
        for token, idf_value in scorer._idf.items():
            assert idf_value >= 0.0, f"IDF for '{token}' is negative: {idf_value}"

    def test_tie_breaking_by_skill_id(self):
        """When scores tie, results are sorted by skill id ascending."""
        # Create three skills: two identical and one different, so the identical
        # pair share the same IDF-based score and tie-break by id.
        # With N=3 and a token appearing in 2 skills, idf = log(3/3) = 0.
        # So we use phrase matching which doesn't depend on IDF.
        skill_a = _make_skill(
            id="claude/aaa",
            name="test",
            tags=["unique_tag"],
            description="A special description",
            instructions="special instructions",
        )
        skill_b = _make_skill(
            id="claude/bbb",
            name="test",
            tags=["unique_tag"],
            description="A special description",
            instructions="special instructions",
        )
        skill_c = _make_skill(
            id="claude/ccc",
            name="other",
            tags=["different"],
            description="Something else entirely",
            instructions="different instructions",
        )
        skills = {s.id: s for s in [skill_c, skill_b, skill_a]}
        scorer = SearchScorer(skills)
        # Use a phrase that matches both skill_a and skill_b descriptions
        query = parse_query('"special description"')
        results = scorer.search(query)
        assert len(results) == 2
        assert results[0].skill.id == "claude/aaa"
        assert results[1].skill.id == "claude/bbb"
        assert results[0].score == results[1].score == 1.0
