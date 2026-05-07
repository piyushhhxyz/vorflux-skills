"""Search engine that wires together query parsing, filtering, and TF-IDF scoring."""

from api.models import SearchResult, SearchResponse, SkillDocument
from api.query_parser import parse_query
from api.scorer import TFIDFScorer

PHRASE_MATCH_BONUS: float = 0.5
"""Score bonus applied when a quoted phrase appears as a substring in the description."""


class SearchEngine:
    """Full-text search over a corpus of SkillDocument objects."""

    def __init__(self, skills: list[SkillDocument]) -> None:
        """Store the skills list and initialize a TFIDFScorer with them."""
        self.skills = skills
        self.scorer = TFIDFScorer(skills)

    def search(self, raw_query: str, limit: int = 10) -> SearchResponse:
        """Execute a search and return ranked, normalized results.

        Steps:
        1. Parse the raw query into keywords, phrases, tag/platform filters.
        2. Apply platform filters (if any).
        3. Apply tag filters (if any).
        4. Score remaining skills via TF-IDF on keywords + phrase words.
        5. Add phrase-match bonus (PHRASE_MATCH_BONUS per phrase found as substring in description).
        6. Handle filter-only queries (no keywords/phrases) by assigning score 1.0.
        7. Filter out zero-score results (unless filter-only).
        8. Sort descending, normalize so top = 1.0, apply limit.
        9. Return a SearchResponse.
        """
        parsed = parse_query(raw_query)

        # --- 1. Platform filtering ---
        candidates = list(self.skills)
        if parsed.platform_filters:
            candidates = [
                s for s in candidates
                if s.platform.lower() in parsed.platform_filters
            ]

        # --- 2. Tag filtering ---
        if parsed.tag_filters:
            candidates = [
                s for s in candidates
                if any(
                    tag.lower() in parsed.tag_filters
                    for tag in s.tags
                )
            ]

        # --- 3. Determine if this is a filter-only query ---
        has_text_query = bool(parsed.keywords or parsed.phrases)

        # --- 4. Build TF-IDF search terms from keywords + phrase words ---
        search_terms: list[str] = list(parsed.keywords)
        for phrase in parsed.phrases:
            search_terms.extend(phrase.split())

        # --- 5. Score each candidate ---
        scored_results: list[SearchResult] = []
        for skill in candidates:
            if has_text_query:
                score, matched_fields = self.scorer.score(skill, search_terms)

                # Phrase substring bonus
                if parsed.phrases:
                    desc_lower = skill.description.lower()
                    for phrase in parsed.phrases:
                        if phrase in desc_lower:
                            score += PHRASE_MATCH_BONUS
                            if "description" not in matched_fields:
                                matched_fields = sorted(set(matched_fields) | {"description"})

                scored_results.append(SearchResult(
                    skill=skill,
                    score=score,
                    matched_fields=matched_fields,
                ))
            else:
                # Filter-only query: every surviving candidate gets score 1.0
                scored_results.append(SearchResult(
                    skill=skill,
                    score=1.0,
                    matched_fields=[],
                ))

        # --- 6. Filter out zero-score results (only when there IS a text query) ---
        if has_text_query:
            scored_results = [r for r in scored_results if r.score > 0.0]

        # --- 7. Sort by score descending ---
        scored_results.sort(key=lambda r: r.score, reverse=True)

        # Total count before applying limit
        total = len(scored_results)

        # --- 8. Normalize scores so top result = 1.0 ---
        if scored_results:
            max_score = scored_results[0].score
            if max_score > 0:
                scored_results = [
                    SearchResult(
                        skill=r.skill,
                        score=r.score / max_score,
                        matched_fields=r.matched_fields,
                    )
                    for r in scored_results
                ]

        # --- 9. Apply limit ---
        limited_results = scored_results[:limit]

        return SearchResponse(
            query=raw_query,
            total=total,
            results=limited_results,
        )
