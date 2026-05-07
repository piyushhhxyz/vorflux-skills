import pytest
from api.query_parser import parse_query, ParsedQuery


class TestParseQuery:
    def test_simple_single_keyword(self):
        result = parse_query("docker")
        assert result.keywords == ["docker"]
        assert result.phrases == []
        assert result.tag_filters == []
        assert result.platform_filters == []

    def test_multiple_keywords(self):
        result = parse_query("docker setup")
        assert result.keywords == ["docker", "setup"]
        assert result.phrases == []
        assert result.tag_filters == []
        assert result.platform_filters == []

    def test_quoted_phrase_double_quotes(self):
        result = parse_query('"api docs"')
        assert result.phrases == ["api docs"]
        assert result.keywords == []

    def test_quoted_phrase_single_quotes(self):
        result = parse_query("'api docs'")
        assert result.phrases == ["api docs"]
        assert result.keywords == []

    def test_tag_filter(self):
        result = parse_query("tag:devops")
        assert result.tag_filters == ["devops"]
        assert result.keywords == []

    def test_multiple_tag_filters(self):
        result = parse_query("tag:testing tag:jest")
        assert result.tag_filters == ["testing", "jest"]
        assert result.keywords == []

    def test_platform_filter(self):
        result = parse_query("platform:claude")
        assert result.platform_filters == ["claude"]
        assert result.keywords == []

    def test_combined_query(self):
        result = parse_query("generate tag:testing platform:claude")
        assert result.keywords == ["generate"]
        assert result.tag_filters == ["testing"]
        assert result.platform_filters == ["claude"]

    def test_empty_query(self):
        result = parse_query("")
        assert result.keywords == []
        assert result.phrases == []
        assert result.tag_filters == []
        assert result.platform_filters == []

    def test_whitespace_only_query(self):
        result = parse_query("   ")
        assert result.keywords == []
        assert result.phrases == []
        assert result.tag_filters == []
        assert result.platform_filters == []

    def test_case_insensitivity(self):
        result = parse_query("Docker TAG:DevOps")
        assert result.keywords == ["docker"]
        assert result.tag_filters == ["devops"]
