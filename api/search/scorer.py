import math
import re

from api.models.skill import Skill, SearchResult
from api.search.query_parser import ParsedQuery


FIELD_WEIGHTS: dict[str, float] = {
    "name": 3.0,
    "tags": 2.5,
    "description": 1.5,
    "instructions": 1.0,
}


class SearchScorer:
    """TF-IDF relevance scoring engine for skills."""

    def __init__(self, skills: dict[str, Skill]) -> None:
        self._skills: dict[str, Skill] = skills
        self._corpus: dict[str, dict[str, list[str]]] = {}
        self._idf: dict[str, float] = {}
        self._field_texts: dict[str, dict[str, str]] = {}
        self._build_corpus()
        self._build_idf()

    def _tokenize(self, text: str) -> list[str]:
        """Lowercase and split on non-alphanumeric characters, filter empties."""
        return [t for t in re.split(r'[^a-z0-9]+', text.lower()) if t]

    def _build_corpus(self) -> None:
        """Tokenize each skill's searchable fields and store tokens + original text."""
        for skill_id, skill in self._skills.items():
            tags_text = " ".join(skill.tags)
            field_raw: dict[str, str] = {
                "name": skill.name,
                "tags": tags_text,
                "description": skill.description,
                "instructions": skill.instructions,
            }
            self._corpus[skill_id] = {
                field: self._tokenize(text) for field, text in field_raw.items()
            }
            self._field_texts[skill_id] = {
                field: text.lower() for field, text in field_raw.items()
            }

    def _build_idf(self) -> None:
        """Compute IDF for every unique token across the corpus."""
        n = len(self._skills)
        if n == 0:
            return

        # Collect document frequency: how many skills contain each token (any field)
        df: dict[str, int] = {}
        for skill_id, fields in self._corpus.items():
            # Gather all unique tokens across all fields for this skill
            skill_tokens: set[str] = set()
            for tokens in fields.values():
                skill_tokens.update(tokens)
            for token in skill_tokens:
                df[token] = df.get(token, 0) + 1

        for token, doc_freq in df.items():
            # Floor at 0 so that terms appearing in every document in a small
            # corpus never receive a negative weight.
            self._idf[token] = max(0.0, math.log(n / (1 + doc_freq)))

    def _tf(self, token: str, tokens: list[str]) -> float:
        """Compute term frequency of a token in a token list."""
        if not tokens:
            return 0.0
        return tokens.count(token) / len(tokens)

    def search(self, query: ParsedQuery) -> list[SearchResult]:
        """Score all skills against the parsed query and return ranked results."""
        if not query.keywords and not query.phrases:
            return []

        raw_scores: dict[str, float] = {}
        matched: dict[str, set[str]] = {}

        for skill_id in self._skills:
            score = 0.0
            skill_matched: set[str] = set()

            # Keyword scoring (TF-IDF)
            for keyword in query.keywords:
                idf = self._idf.get(keyword, 0.0)
                for field, weight in FIELD_WEIGHTS.items():
                    tokens = self._corpus[skill_id][field]
                    tf = self._tf(keyword, tokens)
                    contribution = tf * idf * weight
                    if contribution > 0:
                        score += contribution
                        skill_matched.add(field)

            # Phrase scoring (substring match)
            for phrase in query.phrases:
                for field, weight in FIELD_WEIGHTS.items():
                    field_text = self._field_texts[skill_id][field]
                    if phrase in field_text:
                        score += weight * 2.0
                        skill_matched.add(field)

            if score > 0:
                raw_scores[skill_id] = score
                matched[skill_id] = skill_matched

        if not raw_scores:
            return []

        # Normalize scores
        max_score = max(raw_scores.values())
        normalized: dict[str, float] = {}
        for skill_id, score in raw_scores.items():
            normalized[skill_id] = score / max_score if max_score > 0 else 1.0

        # Sort by score descending, then skill id ascending for ties
        sorted_ids = sorted(
            normalized.keys(),
            key=lambda sid: (-normalized[sid], sid),
        )

        results: list[SearchResult] = []
        for skill_id in sorted_ids:
            results.append(
                SearchResult(
                    skill=self._skills[skill_id],
                    score=normalized[skill_id],
                    matched_fields=sorted(matched[skill_id]),
                )
            )

        return results
