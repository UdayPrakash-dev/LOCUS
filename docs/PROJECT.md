# LOCUS Hybrid

Code snapshot · [6163958](https://github.com/UdayPrakash-dev/LOCUS/commit/6163958dc875fab9e130cdf7f7aa3e08a913c849) · 22 December 2026 · `v2-infra`

The [v1.0.0 engine](https://github.com/UdayPrakash-dev/LOCUS/tree/v1.0.0) implements positional retrieval over Reuters-21578 in Python. The v2 branch uses OpenSearch for ranking and FastAPI for the HTTP interface. The current search path reads a disposable sample index. It has no user or document authorization yet.

## Current service

[Compose](../compose.yaml) runs PostgreSQL 16, OpenSearch 2.19.8 and the API. [src/main.py](../src/main.py) registers the [probe routes](../src/api/health.py) and [search route](../src/api/search.py).

| Request | Behavior |
| --- | --- |
| GET /health | Returns 200 when the API responds. No dependency calls. |
| GET /ready | Runs PostgreSQL SELECT 1 and checks OpenSearch cluster health. Returns 200 if both succeed and the cluster is green or yellow. Otherwise returns 503 with a boolean per dependency. |
| POST /search | Strips surrounding whitespace from query and accepts 1–500 characters. top_k defaults to 10 and accepts 1–100. Returns an array of id, title and score. |

Search sends a multi_match query to `test_docs` over `title^2` and `body`. The title boost gives title matches more weight. PostgreSQL participates in readiness but does not supply search hits. Readiness alone cannot establish that the index exists.

## Local checks

Use a disposable development stack configured from [.env.example](../.env.example). Keep actual values local. Run from the repository root with Docker Compose and uv installed.

**The [seed script](../scripts/seed_test.py) deletes and recreates test_docs.** Verify OPENSEARCH_URL points to the disposable local service before running either seed command. The example pins it to loopback.

```bash
docker compose up -d --build
curl -i http://127.0.0.1:8000/ready
```

Once ready, run the following checks.

```bash
OPENSEARCH_URL=http://127.0.0.1:9200 uv run python scripts/seed_test.py
OPENSEARCH_URL=http://127.0.0.1:9200 uv run python scripts/seed_test.py
curl -i http://127.0.0.1:8000/search -H 'Content-Type: application/json' \
  -d '{"query":"distillation","top_k":3}'
```

Both seed runs should count ten documents and find only doc-01 for a body match on distillation. The API should return doc-01, “Compressing neural networks”. Check that whitespace-only queries and top_k outside the range return 422.

For each dependency separately, stop it on the local stack, check that /health stays at 200 and /ready reports 503 with the affected flag false, then restart it and wait for 200 before testing the other dependency.

## Planned architecture

The December 22 plan supersedes the December 16 schedule. The following stages describe intended behavior.

1. **Ingestion and recovery.** Save metadata and an indexing job in one PostgreSQL transaction. A worker parses text PDFs, DOCX and Markdown, chunks the text and indexes embeddings, text and access tags. Test recovery by interrupting the worker and checking for missing or duplicated chunks.
2. **Retrieval.** Resolve the caller and restrict both lexical and vector candidates by owner and group before fusion. Merge ranks with reciprocal rank fusion and rerank the top 20 with MiniLM.
3. **Answers.** Ground /ask in authorized chunks. Use Groq with a local Ollama fallback. Validate citations against retrieved chunks and abstain when support is weak. Test insufficient evidence and cross-user isolation before release.
4. **Deployment.** Target a single server with HTTPS, rate limits, tracing and failure tests. Scans, table extraction, exactly-once processing and high availability are outside the initial scope. Retriever fine-tuning and versioned index swaps are optional follow-up work.

## Evaluation record

No live checks or benchmark results were verified during this documentation pass. The sample corpus checks API behavior only.

Use FiQA dev to compare BM25, dense retrieval, fusion and reranking on the same queries. Cross-check nDCG@10, Recall@100 and MRR@10 against a reference implementation before freezing the baseline. Record latency with the hardware and workload. Inspect misses and regressions alongside aggregate scores.

For each run, record the date, commit, corpus split, index and model settings, baseline, one change, measured values, failure cases, raw evidence link and resulting decision. Keep large artifacts outside Git.
