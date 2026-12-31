# LOCUS-Hybrid

LOCUS-Hybrid is a FastAPI search service backed by PostgreSQL and OpenSearch. You upload PDF and Markdown files, a background worker processes them, and you search them by keyword. This guide covers running it locally.

## Prerequisites

- Docker Compose
- Python 3.12 or later
- `uv`

Create a local environment file and fill in the PostgreSQL username, password, and database name:

```bash
cp .env.example .env
```

For local commands, set `POSTGRES_HOST=127.0.0.1`, `POSTGRES_PORT=5432`, and `OPENSEARCH_URL=http://localhost:9200` in `.env`. Compose supplies the service hostnames to the API container itself.

## Install development dependencies

```bash
uv sync --dev
```

## Start the services

```bash
docker compose up --build -d
docker compose ps
```

The API is available at `http://localhost:8000`. Interactive API docs are at `http://localhost:8000/docs`.

## Seed the search index

```bash
uv run python scripts/seed_test.py
```

The script creates or replaces the `test_docs` index with 10 fixed documents. Run it before the first search test. It does not need to be run after a normal container restart.

## Run the tests

Stop the worker first, or it may take the jobs that the tests create. Then run:

```bash
uv run --env-file .env python -m pytest -v
```

The search tests use the running OpenSearch service and the seeded `test_docs` index.

## Check data persists after restart

Restart the services without reseeding, then run the tests again:

```bash
docker compose restart
uv run --env-file .env python -m pytest -v
```

## Upload and search your own files

Create the database tables, then start the worker in its own terminal:

```bash
uv run --env-file .env alembic upgrade head
uv run --env-file .env python -m src.worker
```

The API searches the seeded sample documents by default. Point it at uploaded files instead:

```bash
SEARCH_INDEX=chunks docker compose up --build -d api
```

| Request | What it does |
| --- | --- |
| `POST /documents` | Upload a PDF or Markdown file (up to 50 MB) |
| `PUT /documents/{id}` | Replace a document with a new version |
| `DELETE /documents/{id}` | Delete a document |
| `GET /jobs/{id}` | See whether the work is pending, running, done or failed |
| `POST /search` | Search by keyword |

```bash
curl -F "file=@paper.pdf" localhost:8000/documents
curl localhost:8000/search -H "Content-Type: application/json" -d '{"query": "knowledge distillation"}'
```

## How uploads are processed

An upload, replacement or deletion saves the change and an indexing job in one PostgreSQL transaction, and returns a job ID. The worker then does the slow part: it parses the file, splits it into chunks, stores them in PostgreSQL and indexes them in OpenSearch.

PostgreSQL is the source of truth. The search index is a copy that can be rebuilt from it.

### What is guaranteed

- A job runs **at least once**. It may run again after an error or a crash. This is safe, because chunk IDs are fixed and repeats replace earlier chunks.
- Temporary errors are retried, up to 3 attempts in total. Any other error marks the job as `failed` with a reason.
- If the worker dies, its job is retried once it has been running for 10 minutes. A test kills the worker halfway and checks that no chunks are lost or duplicated.
- If a new version of a document cannot be processed, the old version stays searchable.

### Limits

- Tested on one machine, with one worker process at a time.
- New, changed and deleted documents take a moment to show up in search.
- After a crash, old and new versions of a document can both appear until the job is retried.
- Only PDF and Markdown files are supported. Scanned PDFs are rejected, because they contain no text.
- Uploaded files stay on disk after a document is replaced or deleted.

## Rebuild the search index

Stop the worker, then run:

```bash
uv run --env-file .env python -m scripts.rebuild_index
```

This copies all chunks from PostgreSQL into a new index and checks the count. Only then does it switch `chunks` to the new index and remove the old one, so search keeps working throughout. If anything fails before the switch, the old index stays in use.
