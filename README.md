# docu-mind

**Internal intranet document extraction pipeline** — ingest documents, extract structured data with an LLM, and search through results via a clean web UI.

![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.136+-green.svg)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Docker Build](https://github.com/paluigi-moltis/docu-mind/actions/workflows/release-docker.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌────────────┐     ┌──────────┐
│  Frontend   │────▶│  FastAPI API │────▶│  Pipeline  │────▶│ LanceDB  │
│ HTMX+BS5    │     │  (Routes)    │     │ Extract+LLM│     │ Storage  │
└─────────────┘     └──────────────┘     └────────────┘     └──────────┘
                          │
                   ┌──────┴──────┐
                   │  RSS Loop   │ (background)
                   └─────────────┘
```

### How it works

1. **Ingest** — Upload PDFs/DOCX files, submit web URLs, or configure RSS feeds.
2. **Extract** — [`markitdown`](https://github.com/microsoft/markitdown) converts documents to markdown text.
3. **Structure** — [`outlines`](https://github.com/outlines-dev/outlines) sends the text to an OpenAI-compatible LLM, forcing it to return data matching your Pydantic schema.
4. **Store** — Results land in [LanceDB](https://lancedb.github.io/lancedb/) (local, serverless).
5. **Browse** — Filter and search via the Bootstrap 5 dashboard with dynamic filters generated from your schema.

## Quick Start

### 1. Install dependencies

```bash
git clone https://github.com/paluigi/docu-mind.git
cd docu-mind
uv sync
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your LLM credentials:

```env
LLM_API_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-your-key-here
LLM_MODEL=gpt-4o-mini
RSS_POLL_INTERVAL=1800
```

> **Any OpenAI-compatible API works** — OpenRouter, Ollama, vLLM, Azure OpenAI, etc. Just set the base URL and key accordingly.

### 3. Define your extraction schema

Edit `schemas/active_schema.json` to define which fields the LLM should extract from each document. See [Schema Guide](#schema-guide) below.

### 4. Run

```bash
uv run uvicorn docu_mind.main:app --host 0.0.0.0 --port 8000
```

Open [http://localhost:8000](http://localhost:8000).

## Docker

A pre-built image is available on Docker Hub and is automatically published on every [release](https://github.com/paluigi-moltis/docu-mind/releases).

### Pull & run

```bash
docker run -d \
  --name docu-mind \
  -p 8000:8000 \
  -e LLM_API_BASE_URL=https://api.openai.com/v1 \
  -e LLM_API_KEY=*** \
  -e LLM_MODEL=gpt-4o-mini \
  -v docu-mind-data:/app/data \
  -v docu-mind-uploads:/app/uploads \
  paluigimoltis/docu-mind:latest
```

> Replace `paluigimoltis` with your Docker Hub username if you build from source.

### Build from source

```bash
git clone https://github.com/paluigi-moltis/docu-mind.git
cd docu-mind
docker build -t docu-mind .
docker run -d -p 8000:8000 --env-file .env docu-mind
```

Open [http://localhost:8000](http://localhost:8000).

## Schema Guide

The extraction schema is a **flat JSON file** (`schemas/active_schema.json`) that defines the fields the LLM will extract from each document. The app dynamically generates a Pydantic model from this file at startup.

### Supported type hints

| JSON value | Python type | Description |
|---|---|---|
| `"string"` | `str` | Free-form text |
| `"int"` | `int` | Integer |
| `"float"` | `float` | Floating-point number |
| `"bool"` | `bool` | Boolean |
| `"enum:A,B,C"` | `Enum` | Constrained choice from comma-separated values |

### Example schema

```json
{
  "title": "string",
  "summary": "string",
  "category": "enum:Technology,Science,Health,Business,Politics,Entertainment,Sports,Education,Other",
  "sentiment": "enum:Positive,Neutral,Negative",
  "key_topics": "string",
  "relevance_score": "float",
  "author": "string",
  "language": "string"
}
```

### How the schema drives the app

- **Dashboard filters** — The sidebar on the dashboard page is **dynamically generated** from the schema. `string` fields get text inputs, `enum` fields get dropdown selects. Changing any filter triggers an HTMX search.
- **Document cards** — Each card displays all schema fields as badges.
- **LLM extraction** — The schema is converted to a JSON Schema and sent to the LLM as part of the prompt, ensuring structured output.
- **LanceDB columns** — Each schema field becomes a column in the `documents` table (alongside system columns: `id`, `source_type`, `source`, `created_at`).

### Changing the schema

1. Edit `schemas/active_schema.json`.
2. Restart the application.
3. ⚠️ **Existing documents are not re-processed.** Only new documents will use the updated schema. To re-process, delete the `data/lancedb` directory.

### Advanced schema example

```json
{
  "headline": "string",
  "summary": "string",
  "domain": "enum:Finance,Healthcare,Technology,Legal,Education,Government",
  "urgency": "enum:Low,Medium,High,Critical",
  "entities_mentioned": "string",
  "date_referenced": "string",
  "confidence_score": "float",
  "is_regulatory": "bool",
  "source_reliability": "enum:Official,News Outlet,Social Media,Blog,Unknown"
}
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Dashboard page |
| `GET` | `/setup` | Setup & management page |
| `GET` | `/search` | Search/filter documents (HTMX) |
| `POST` | `/upload` | Upload & process a file |
| `POST` | `/submit-url` | Submit a URL for processing |
| `POST` | `/rss/add` | Add an RSS feed |
| `POST` | `/rss/remove` | Remove an RSS feed |
| `GET` | `/rss/list` | List RSS feeds (HTMX fragment) |
| `GET` | `/download/{file_id}` | Download an uploaded file |

## Tech Stack

| Component | Technology |
|---|---|
| Backend | FastAPI + Uvicorn |
| Text extraction | markitdown (Microsoft) |
| LLM integration | outlines (structured generation) |
| Database | LanceDB (local, embedded) |
| Frontend | Jinja2 + HTMX + Bootstrap 5 |
| Data handling | Polars |
| Config | python-dotenv |

## Project Structure

```
docu-mind/
├── .github/
│   └── workflows/
│       └── docker-publish.yml    # ← Build & push on release
├── Dockerfile
├── .dockerignore
├── pyproject.toml
├── .env.example
├── schemas/
│   └── active_schema.json       # ← Your extraction schema
├── uploads/                      # Uploaded files stored here
├── data/
│   └── lancedb/                  # LanceDB data (auto-created)
└── src/docu_mind/
    ├── main.py                   # FastAPI app + lifespan
    ├── config.py                 # Environment config
    ├── schema_loader.py          # JSON → Pydantic model
    ├── database.py               # LanceDB wrapper
    ├── extraction.py             # markitdown extraction
    ├── llm_pipeline.py           # outlines LLM pipeline
    ├── pipeline.py               # End-to-end orchestration
    ├── rss_service.py            # feedparser RSS parsing
    ├── routes/
    │   ├── pages.py              # Full HTML pages
    │   └── api.py                # HTMX API endpoints
    ├── templates/
    │   ├── base.html
    │   ├── dashboard.html
    │   ├── setup.html
    │   └── partials/
    │       ├── document_cards.html
    │       └── rss_feed_list.html
    └── static/
        └── style.css
```

## License

MIT
