# Vorflux Skills Search API

A FastAPI-based search API for discovering AI agent skills across multiple platforms (Claude, Agents, Gemini, OpenCode). Skills are defined as `SKILL.md` files with YAML frontmatter, and the API provides TF-IDF relevance-ranked search with support for keyword, phrase, tag, and platform filtering.

## Installation

```bash
pip install -r requirements.txt
```

## Running the API Server

```bash
# From the repository root (uses the current directory to scan for skills)
uvicorn api.main:app --reload

# Or specify a custom skills base directory
SKILLS_BASE_DIR=/path/to/skills uvicorn api.main:app --reload
```

The server starts at `http://127.0.0.1:8000`. Interactive API docs are available at `http://127.0.0.1:8000/docs`.

## API Endpoints

### `GET /api/skills/search?q=<query>&limit=<n>`

Search skills by keyword with relevance scoring.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `q` | string | *(required)* | Search query (see syntax below) |
| `limit` | int | 10 | Maximum results to return (1–100) |

### `GET /api/skills`

List all indexed skills (unranked).

## Query Syntax

The `q` parameter supports four kinds of tokens that can be freely combined:

| Syntax | Example | Description |
|--------|---------|-------------|
| `keyword` | `docker` | Bare word — matched against skill name, tags, and description via TF-IDF |
| `"phrase"` | `"unit tests"` | Quoted phrase — words are scored individually **plus** a bonus when the exact phrase appears as a substring in the description |
| `tag:<value>` | `tag:devops` | Tag filter — only return skills whose tags include the given value |
| `platform:<value>` | `platform:claude` | Platform filter — only return skills on the specified platform |

### Examples

```
docker                          # keyword search
"api docs"                      # phrase search
tag:devops                      # filter by tag
platform:claude                 # filter by platform
generate tag:testing            # keyword + tag filter
"unit tests" platform:opencode  # phrase + platform filter
```

## Running Tests

```bash
python -m pytest tests/ -v
```

## Project Structure

```
api/
├── __init__.py
├── main.py            # FastAPI app with lifespan-based initialization
├── models.py          # Pydantic data models (SkillDocument, SearchResult, SearchResponse)
├── indexer.py         # Filesystem scanner and YAML frontmatter parser
├── query_parser.py    # Query string parser (keywords, phrases, tag/platform filters)
├── scorer.py          # TF-IDF scorer with field-weighted relevance ranking
└── search.py          # Search engine orchestrator (parse → filter → score → normalize)
tests/
├── test_api.py        # Integration tests for FastAPI endpoints
├── test_indexer.py    # Unit tests for SKILL.md parsing and loading
├── test_query_parser.py # Unit tests for query parsing
├── test_scorer.py     # Unit tests for TF-IDF scoring
└── test_search.py     # Unit tests for search engine orchestration
```
