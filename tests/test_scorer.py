import pytest
from api.models import SkillDocument
from api.scorer import TFIDFScorer, FIELD_WEIGHTS


def _make_skill(
    name: str = "pdf",
    description: str = "Generate PDF documents",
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
        file_path=f".claude/skills/{name}/SKILL.md",
    )


# Small corpus of 3 synthetic skills for multi-skill tests
def _build_corpus() -> list[SkillDocument]:
    return [
        _make_skill(
            name="pdf",
            description="Generate PDF documents",
            tags=["pdf", "export", "report"],
        ),
        _make_skill(
            name="docker-setup",
            description="Set up Docker containers for deployment",
            tags=["docker", "containers", "devops"],
        ),
        _make_skill(
            name="test-gen",
            description="Generate unit tests and integration tests",
            tags=["testing", "pytest", "jest"],
        ),
    ]


class TestTokenize:
    def test_splits_on_non_alphanumeric_and_lowercases(self):
        corpus = [_make_skill()]
        scorer = TFIDFScorer(corpus)
        tokens = scorer._tokenize("Hello-World! Foo_Bar 123")
        assert "hello" in tokens
        assert "world" in tokens
        assert "foo" in tokens
        assert "bar" in tokens
        assert "123" in tokens

    def test_filters_short_tokens(self):
        corpus = [_make_skill()]
        scorer = TFIDFScorer(corpus)
        tokens = scorer._tokenize("I am a big dog")
        # "I", "a" have len < 2, should be filtered
        assert "i" not in tokens
        assert "a" not in tokens
        assert "am" in tokens
        assert "big" in tokens
        assert "dog" in tokens


class TestTF:
    def test_returns_correct_frequency_ratio(self):
        corpus = [_make_skill()]
        scorer = TFIDFScorer(corpus)
        tokens = ["docker", "docker", "setup", "config"]
        tf = scorer._tf("docker", tokens)
        assert tf == pytest.approx(2 / 4)

    def test_returns_zero_for_empty_tokens(self):
        corpus = [_make_skill()]
        scorer = TFIDFScorer(corpus)
        assert scorer._tf("docker", []) == 0.0


class TestIDF:
    def test_rare_term_has_higher_idf_than_common_term(self):
        corpus = _build_corpus()
        scorer = TFIDFScorer(corpus)
        # "generate" appears in description of "pdf" and "test-gen" (2 docs)
        idf_common = scorer._idf("generate", "description")
        # "docker" appears in description of only "docker-setup" (1 doc)
        idf_rare = scorer._idf("docker", "description")
        assert idf_rare > idf_common


class TestScore:
    def test_name_match_scores_higher_than_description_only(self):
        corpus = _build_corpus()
        scorer = TFIDFScorer(corpus)
        # "pdf" matches name of skill[0] (weight 3.0) and also description
        score_name, fields_name = scorer.score(corpus[0], ["pdf"])
        # Create a skill where "pdf" only appears in description
        desc_only_skill = _make_skill(
            name="exporter",
            description="Export data to pdf format",
            tags=[],
        )
        score_desc, fields_desc = scorer.score(desc_only_skill, ["pdf"])
        assert score_name > score_desc

    def test_unrelated_terms_return_zero(self):
        corpus = _build_corpus()
        scorer = TFIDFScorer(corpus)
        score, matched = scorer.score(corpus[0], ["xylophone", "quantum"])
        assert score == 0.0
        assert matched == []

    def test_matched_fields_are_correct(self):
        corpus = _build_corpus()
        scorer = TFIDFScorer(corpus)
        # "pdf" appears in name and description and tags of corpus[0]
        score, matched = scorer.score(corpus[0], ["pdf"])
        assert "name" in matched
        # "generate" appears in description
        score2, matched2 = scorer.score(corpus[0], ["generate"])
        assert "description" in matched2

    def test_corpus_relative_ranking(self):
        """Skills most relevant to a search term should rank highest."""
        corpus = _build_corpus()
        scorer = TFIDFScorer(corpus)

        # Score all skills for "docker"
        scores = []
        for skill in corpus:
            s, _ = scorer.score(skill, ["docker"])
            scores.append((skill.name, s))

        scores.sort(key=lambda x: x[1], reverse=True)
        # docker-setup should rank first for "docker"
        assert scores[0][0] == "docker-setup"

    def test_tags_match_contributes_to_score(self):
        corpus = _build_corpus()
        scorer = TFIDFScorer(corpus)
        # "devops" is a tag of docker-setup
        score, matched = scorer.score(corpus[1], ["devops"])
        assert score > 0.0
        assert "tags" in matched
