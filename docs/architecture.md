# Architecture — Company Brain

This document describes the architecture, data flow, access control boundaries, and key engineering decisions for **Company Brain** (Agentic RAG Capstone).

## System Overview

```mermaid
flowchart LR
    U[User Browser] --> FE["React + Vite + Nginx (3000)"]
    U --> ST["Streamlit Ops Dashboard (8501)"]
    FE -->|/api proxy| API["FastAPI Service (8000)"]
    API --> AUTH["Auth & Sessions (scrypt + Postgres)"]
    API --> ING["Ingestion Pipeline (Docling HybridChunker)"]
    ING --> SRC["Local Fixture / Google Drive / Upload"]
    ING --> PG["PostgreSQL 18 (docs, chunks, FTS, cache, logs)"]
    ING --> QD["Qdrant (3072-d Gemini embeddings)"]
    API --> RET["Hybrid Retrieval (Qdrant + Postgres FTS + RRF)"]
    RET --> PG
    RET --> QD
    API --> QA["Grounded /ask + Citation Verifier"]
    QA --> LLM["LLMClient (Gemini | Groq | OpenRouter + Fallback)"]
    QA --> MCP["mcp-server-fetch (stdio via langchain.mcp)"]
    ST --> PG
```

## Services (`companybrain-automation/docker-compose.yml`)

| Service | Port | Responsibility |
| --- | --- | --- |
| `postgres` | `5432` | Metadata registry (`documents`), chunks + `tsvector` FTS (`chunks`), `sync_state`, `embedding_cache`, `users`, `sessions`, `query_logs` |
| `qdrant` | `6333` | Vector storage (`companybrain_chunks`) with payload indexes (`source_id`, `owner`, `acl`, `mime`, `source_type`, `updated_at`, `doc`) |
| `api` | `8000` | Auth/ACL, ingestion, Docling parsing, hybrid retrieval, grounded `/ask`, MCP client (`mcp-server-fetch`), structured JSON logging |
| `frontend` | `3000` | React 19 + Vite + Tailwind UI served by Nginx with `/api` proxy and `no-store` HTML caching |
| `dashboard` | `8501` | 1-page Streamlit operations dashboard reading PostgreSQL `query_logs` |

## Request & Security Flow

1. **Authentication:** Email/password signup/login uses salted `scrypt` password hashes (`app/auth.py`). Sessions are stored as SHA-256 hashes in PostgreSQL (`sessions`) and accepted via HttpOnly `cb_session` cookie or `Authorization: Bearer <token>`. Google Sign-In reuses the registered callback URL with `intent=login` (`intent=drive` remains for the Drive connector).
2. **Pre-LLM ACL Filtering:** Protected routes derive `owner` from the active session (never from client-supplied `owner` parameters). PostgreSQL and Qdrant filter documents by `owner`/`acl` (plus shared `fixture` corpus in fixture mode) **before** retrieved context reaches the LLM. Cross-user `/chunks` and `/documents/file` access returns `403`.
3. **Hybrid Retrieval:** `GET /search` and `/ask` combine Qdrant cosine similarity search and PostgreSQL full-text search (`plainto_tsquery` + `ts_rank_cd`) using Reciprocal Rank Fusion (`k=60`). Supports `owner` (ACL), `mime`, `folder`, and `date_from`/`date_to` filters.
4. **Grounded `/ask` & Citations:** Numbered context chunks `[1]..[k]` are passed to the active LLM with strict context-only instructions. Citations are verified against retrieved chunk indices; invalid references are dropped and insufficient context triggers `"I do not know"` refusal. Original documents open lazily on demand (`GET /documents/file` or direct Google Drive / MCP URL) with zero latency overhead during search.
5. **MCP Tool Integration:** Public `http(s)` URLs in `/ask` questions invoke the official reference **`mcp-server-fetch`** server over `stdio` via native `langchain.mcp.MCPAdapter` (`MCP_MAX_TOOL_CALLS=2`), blocking loopback/private IPs and logging every call (`server_name`, `tool_name`, `url`, `latency_ms`, `status`). Normal internal document questions skip MCP entirely.
6. **Observability:** Every `/ask` request emits a single-line JSON log (`trace_id`, `question`, `latency_ms`, `token_count`, `provider`, `model`, `retrieved_chunk_ids`, `citation_count`, `rate_limit_hits`, `error_code`, `refused`) to stdout and inserts a row into PostgreSQL `query_logs` read by both Streamlit (`:8501`) and React `/ops`.

## Architecture Decision Records (ADRs)

1. **In-process Docling vs separate `docling-serve` container:** Docling runs inside the `api` container with a persistent `docling_cache` volume to fit comfortably within 8 GB RAM developer machines and avoid extra HTTP serialization overhead while keeping `HybridChunker` + `MarkdownTableSerializer` + OCR fully functional.
2. **Startup background auto-seed vs separate `worker` service:** Initial corpus seeding runs in a daemon thread on FastAPI startup when `documents` is empty (plus manual `/ingest`, `/sync`, and CLI triggers), keeping deployment to a single `docker compose up` command.
3. **Qdrant + PostgreSQL dual index vs pgvector:** Keeping Qdrant for vector search and PostgreSQL 18 for relational metadata, FTS (`tsvector`), auth/sessions, caching, and ops logs matches the assessment recommendation and isolates vector storage cleanly.
4. **`httpx` OpenAI-compatible client for Groq & OpenRouter:** Using existing `httpx` for Groq (`openai/gpt-oss-20b`) and OpenRouter (`nvidia/nemotron-3.5-lightning:free`) avoids installing additional SDK packages while preserving zero-code-change switching via `PROVIDER=gemini|groq|openrouter` and automatic failover via `FALLBACK_PROVIDER`. Embeddings remain on Gemini (`models/gemini-embedding-001`) because Groq has no embeddings endpoint and OpenRouter free embeddings are inconsistent.
5. **Official `mcp-server-fetch` over `stdio`:** Running the Python `mcp-server-fetch` package inside the existing Python 3.12 `api` image avoids adding a separate Node/`uv` runtime or extra container while keeping a real third-party MCP protocol client (`langchain.mcp.MCPAdapter`).
