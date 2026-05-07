import re
from dataclasses import dataclass, field


@dataclass
class ParsedQuery:
    keywords: list[str] = field(default_factory=list)  # individual search terms, lowercased
    phrases: list[str] = field(default_factory=list)  # quoted multi-word phrases, lowercased
    tag_filters: list[str] = field(default_factory=list)  # values from "tag:<value>" prefixes, lowercased
    platform_filters: list[str] = field(default_factory=list)  # values from "platform:<value>" prefixes, lowercased


def parse_query(raw_query: str) -> ParsedQuery:
    """
    Parse a raw query string into structured components.

    Rules:
    1. Extract quoted phrases: "docker setup" -> phrases=["docker setup"]
       Support both double and single quotes.
    2. Extract tag filters: tag:devops -> tag_filters=["devops"]
       Remove from remaining text after extraction.
    3. Extract platform filters: platform:claude -> platform_filters=["claude"]
       Remove from remaining text after extraction.
    4. Remaining text is split on whitespace into individual keywords.
    5. All values are lowercased.
    6. Empty/whitespace-only queries produce empty ParsedQuery (all lists empty).
    """
    if not raw_query or not raw_query.strip():
        return ParsedQuery()

    text = raw_query

    # 1. Extract quoted phrases (both single and double quotes)
    phrase_pattern = r"""(['"])(.*?)\1"""
    phrase_matches = re.findall(phrase_pattern, text)
    phrases = [match[1].lower() for match in phrase_matches if match[1].strip()]
    # Remove matched phrases from text
    text = re.sub(phrase_pattern, " ", text)

    # 2. Extract tag filters: tag:<value>
    tag_pattern = r"\btag:(\S+)"
    tag_matches = re.findall(tag_pattern, text, re.IGNORECASE)
    tag_filters = [t.lower() for t in tag_matches]
    # Remove matched tag filters from text
    text = re.sub(tag_pattern, " ", text, flags=re.IGNORECASE)

    # 3. Extract platform filters: platform:<value>
    platform_pattern = r"\bplatform:(\S+)"
    platform_matches = re.findall(platform_pattern, text, re.IGNORECASE)
    platform_filters = [p.lower() for p in platform_matches]
    # Remove matched platform filters from text
    text = re.sub(platform_pattern, " ", text, flags=re.IGNORECASE)

    # 4. Remaining text split on whitespace into keywords
    keywords = [word.lower() for word in text.split() if word.strip()]

    return ParsedQuery(
        keywords=keywords,
        phrases=phrases,
        tag_filters=tag_filters,
        platform_filters=platform_filters,
    )
