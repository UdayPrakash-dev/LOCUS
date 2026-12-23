# LOCUS-Hybrid

LOCUS-Hybrid is a FastAPI search service backed by PostgreSQL and OpenSearch. This guide covers the local development stack and the seeded search index used by the first API tests.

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

Load the local settings into the shell so the application can initialize its database and OpenSearch clients, then run pytest:

```bash
set -a
. ./.env
set +a
uv run python -m pytest -v
```

The search tests use the running OpenSearch service and the seeded `test_docs` index.

## Check data persists after restart

Restart the services without reseeding, then run the tests again:

```bash
docker compose restart
uv run python -m pytest -v
```
