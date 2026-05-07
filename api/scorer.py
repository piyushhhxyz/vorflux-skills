"""TF-IDF scorer with field-weighted relevance ranking for skill documents."""

import math
import re
from api.models import SkillDocument

FIELD_WEIGHTS: dict[str, float] = {
    "name": 3.0,
    "tags": 2.0,
    "description": 1.0,
}


class TFIDFScorer:
    def __init__(self, skills: list[SkillDocument]) -> None:
        """
        Build document frequency (DF) maps and pre-tokenize skill fields.

        For each skill, tokenize:
        - name field -> list of tokens
        - tags field -> join all tags into one string with spaces, then tokenize
        - description field -> list of tokens

        For each field, maintain a dict[str, int] counting how many documents
        contain each token in that field.

        Pre-tokenized field tokens are cached in ``self.skill_tokens`` so that
        ``score()`` does not need to re-tokenize on every call.

        Store total document count (self.total_docs) for IDF calculation.
        Store the skills list (self.skills).
        """
        self.skills = skills
        self.total_docs = len(skills)

        # Document frequency maps per field: field -> {term -> doc_count}
        self.df: dict[str, dict[str, int]] = {
            "name": {},
            "tags": {},
            "description": {},
        }

        # Pre-tokenized field tokens per skill: skill_index -> {field -> token_list}
        self.skill_tokens: dict[int, dict[str, list[str]]] = {}

        for idx, skill in enumerate(skills):
            # Tokenize each field and cache the results
            name_tokens_list = self._tokenize(skill.name)
            tags_text = " ".join(skill.tags) if skill.tags else ""
            tags_tokens_list = self._tokenize(tags_text)
            desc_tokens_list = self._tokenize(skill.description)

            self.skill_tokens[idx] = {
                "name": name_tokens_list,
                "tags": tags_tokens_list,
                "description": desc_tokens_list,
            }

            # Update document frequency counts using unique tokens (set)
            for token in set(name_tokens_list):
                self.df["name"][token] = self.df["name"].get(token, 0) + 1
            for token in set(tags_tokens_list):
                self.df["tags"][token] = self.df["tags"].get(token, 0) + 1
            for token in set(desc_tokens_list):
                self.df["description"][token] = self.df["description"].get(token, 0) + 1

    def _tokenize(self, text: str) -> list[str]:
        """Split text on non-alphanumeric chars, lowercase, filter tokens with len < 2."""
        if not text:
            return []
        tokens = re.split(r"[^a-zA-Z0-9]+", text.lower())
        return [t for t in tokens if len(t) >= 2]

    def _tf(self, term: str, tokens: list[str]) -> float:
        """Term frequency: count of term in tokens / len(tokens). Return 0.0 if tokens is empty."""
        if not tokens:
            return 0.0
        count = tokens.count(term)
        return count / len(tokens)

    def _idf(self, term: str, field: str) -> float:
        """
        Inverse document frequency for a term in a specific field.
        IDF = math.log((total_docs + 1) / (df + 1)) + 1
        where df = number of documents containing term in that field.
        """
        df = self.df.get(field, {}).get(term, 0)
        return math.log((self.total_docs + 1) / (df + 1)) + 1

    def _get_field_tokens(self, skill: SkillDocument) -> dict[str, list[str]]:
        """Return pre-tokenized field tokens for a skill, with on-demand fallback.

        Uses the cached ``self.skill_tokens`` map when the skill is part of the
        indexed corpus.  Falls back to live tokenization for ad-hoc skills
        (e.g. during unit tests that pass skills not in the original corpus).
        """
        # Try to find the skill's index in the corpus for a cached lookup
        for idx, s in enumerate(self.skills):
            if s is skill:
                return self.skill_tokens[idx]

        # Fallback: tokenize on the fly for skills not in the corpus
        tags_text = " ".join(skill.tags) if skill.tags else ""
        return {
            "name": self._tokenize(skill.name),
            "tags": self._tokenize(tags_text),
            "description": self._tokenize(skill.description),
        }

    def score(self, skill: SkillDocument, terms: list[str]) -> tuple[float, list[str]]:
        """
        Score a single skill against a list of search terms.

        For each term, for each field (name, tags, description):
          - Get tokens for that field from the skill
          - field_score += tf(term, field_tokens) * idf(term, field) * FIELD_WEIGHTS[field]
          - If field_score > 0, add field name to matched_fields set

        Return (total_score, sorted list of matched_fields).
        """
        total_score = 0.0
        matched_fields: set[str] = set()

        field_tokens_map = self._get_field_tokens(skill)

        for term in terms:
            for field_name, tokens in field_tokens_map.items():
                tf_val = self._tf(term, tokens)
                if tf_val > 0:
                    idf_val = self._idf(term, field_name)
                    field_score = tf_val * idf_val * FIELD_WEIGHTS[field_name]
                    total_score += field_score
                    matched_fields.add(field_name)

        return total_score, sorted(matched_fields)
