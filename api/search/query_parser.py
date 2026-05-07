import re
from dataclasses import dataclass


STOP_WORDS: set[str] = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "in", "on", "at", "to", "for", "of", "with", "by", "from",
    "and", "or", "not", "no", "but", "if", "then", "so", "as",
    "it", "its", "this", "that", "these", "those",
}


@dataclass
class ParsedQuery:
    keywords: list[str]    # individual normalized keywords
    phrases: list[str]     # quoted multi-word phrases (lowercased)


def parse_query(raw_query: str) -> ParsedQuery:
    """Tokenize and normalize a search query string.

    - Extracts quoted phrases (single or double quotes) as phrase matches
    - Splits remaining text into individual keywords
    - Normalizes: lowercase, strip edge punctuation
    - Removes stop words from keywords (NOT from phrases)
    - Filters empty strings
    """
    phrases: list[str] = []

    # Extract quoted phrases first
    phrase_pattern = re.compile(r'"([^"]+)"|\'([^\']+)\'')
    for match in phrase_pattern.finditer(raw_query):
        phrase = (match.group(1) or match.group(2)).lower().strip()
        if phrase:
            phrases.append(phrase)

    # Remove quoted phrases from the raw query to get remaining text
    remaining = phrase_pattern.sub("", raw_query)

    # Split remaining on whitespace, normalize
    tokens = remaining.split()
    keywords: list[str] = []
    for token in tokens:
        # Lowercase and strip non-alphanumeric from edges
        normalized = re.sub(r'^[^a-z0-9]+|[^a-z0-9]+$', '', token.lower())
        if normalized and normalized not in STOP_WORDS:
            keywords.append(normalized)

    return ParsedQuery(keywords=keywords, phrases=phrases)
