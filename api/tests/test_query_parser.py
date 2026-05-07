from api.search.query_parser import parse_query


class TestParseQuery:
    def test_single_keyword(self):
        result = parse_query("docker")
        assert result.keywords == ["docker"]
        assert result.phrases == []

    def test_multiple_keywords(self):
        result = parse_query("docker containers")
        assert result.keywords == ["docker", "containers"]
        assert result.phrases == []

    def test_double_quoted_phrase(self):
        result = parse_query('"ci cd"')
        assert result.keywords == []
        assert result.phrases == ["ci cd"]

    def test_single_quoted_phrase(self):
        result = parse_query("'ci cd'")
        assert result.keywords == []
        assert result.phrases == ["ci cd"]

    def test_mixed_keywords_and_phrases(self):
        result = parse_query('docker "ci cd" deploy')
        assert result.keywords == ["docker", "deploy"]
        assert result.phrases == ["ci cd"]

    def test_stop_word_removal(self):
        result = parse_query("generate a pdf for the report")
        assert result.keywords == ["generate", "pdf", "report"]
        assert result.phrases == []

    def test_stop_words_not_removed_from_phrases(self):
        result = parse_query('"for the win"')
        assert result.keywords == []
        assert result.phrases == ["for the win"]

    def test_punctuation_stripping(self):
        result = parse_query("docker!")
        assert result.keywords == ["docker"]
        assert result.phrases == []

    def test_empty_query(self):
        result = parse_query("")
        assert result.keywords == []
        assert result.phrases == []

    def test_whitespace_only(self):
        result = parse_query("   ")
        assert result.keywords == []
        assert result.phrases == []

    def test_case_insensitivity(self):
        result = parse_query("Docker PDF")
        assert result.keywords == ["docker", "pdf"]
        assert result.phrases == []
