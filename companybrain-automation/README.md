# Company Brain — Automation & RAG Stack

Dockerized full-stack RAG pipeline and web UI for **Company Brain**, running PostgreSQL 18, Qdrant, FastAPI + LangChain (Gemini) + Docling, and the React frontend via Docker Compose.

## Environment Setup

Copy `.env.example` to `.env` inside `companybrain-automation/` and fill in your values:

```env
PROVIDER=gemini
FALLBACK_PROVIDER=
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_EMBEDDING_MODEL=models/gemini-embedding-001
GEMINI_API_KEY=your_gemini_api_key
GROQ_MODEL=openai/gpt-oss-20b
GROQ_API_KEY=
OPENROUTER_MODEL=nvidia/nemotron-3.5-lightning:free
OPENROUTER_API_KEY=

POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=companybrain

GOOGLE_DRIVE_CLIENT_ID=
GOOGLE_DRIVE_CLIENT_SECRET=
GOOGLE_DRIVE_REDIRECT_URI=http://localhost:8000/auth/google/callback

CORPUS_SOURCE=fixture
GDRIVE_FOLDER_ID=1qe1CAk49kNRosyvs9btVcRseQhKJDQrx
GDRIVE_CREDENTIALS_FILE=/app/credentials/credentials.json
GDRIVE_TOKEN_FILE=/app/credentials/token.json

QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=companybrain_chunks

MCP_ENABLED=true
MCP_SERVER_NAME=fetch
MCP_MAX_TOOL_CALLS=2
MCP_FETCH_COMMAND=
MCP_FETCH_ARGS=-m mcp_server_fetch
```

## Run with Docker

From `companybrain-automation/`:

```bash
docker compose up -d --build
```

Services started by Compose (all `env_file` entries are optional so a clean clone boots without `.env`):

- **Frontend (`frontend`)**: `http://localhost:3000`
- **FastAPI (`api`)**: `http://localhost:8000` (multi-stage non-root `appuser`, health check: `GET /health` -> `{"status":"ok"}`)
- **Streamlit Ops Dashboard (`dashboard`)**: `http://localhost:8501` (reads PostgreSQL `query_logs`)
- **PostgreSQL 18 (`postgres`)**: `localhost:5432` (`documents`, `chunks` with `tsvector` FTS, `sync_state`, `embedding_cache`, `users`, `sessions`, `query_logs`)
- **Qdrant (`qdrant`)**: `http://localhost:6333` (vector store for Gemini `models/gemini-embedding-001` embeddings)

On startup, FastAPI initializes the database schema and runs background auto-seeding from `./corpus` when `documents` is empty (or syncs vectors if chunks exist without Qdrant points).

## Authentication & ACL

- Email/password accounts use per-user salted `scrypt` password hashes (`app/auth.py`).
- Sessions are stored as SHA-256 hashes in PostgreSQL (`sessions`) and accepted via HttpOnly `cb_session` cookie or `Authorization: Bearer <token>`.
- Google Sign-In uses `GET /auth/google/login?intent=login` (reusing the registered callback URI `http://localhost:8000/auth/google/callback`); Drive connector authorization uses `?intent=drive`.
- Protected routes derive `owner` from the active session and filter PostgreSQL + Qdrant queries before the LLM sees context (`fixture` corpus remains readable in fixture mode; `drive` and `upload` docs are strictly isolated per owner).

## LLM Providers & Fallback (as of 2026-12-31)

Switch chat providers in `.env` with `PROVIDER=gemini|groq|openrouter` (no code changes needed). Optional `FALLBACK_PROVIDER` automatically handles chat failover if the primary provider fails. Embeddings remain on Gemini (`models/gemini-embedding-001`) because Groq has no embeddings endpoint and OpenRouter free embeddings are inconsistent.

| Provider | Default Chat Model | Transport | Embeddings | Free-Tier Notes (2026-12-31) |
| --- | --- | --- | --- | --- |
| `gemini` | `gemini-3.5-flash-lite` | `langchain` (`init_chat_model`) | `models/gemini-embedding-001` (3072-d) | Chat & embeddings tested live; batched (`batch_size=25`) + PostgreSQL hash cache + 429 exponential backoff/jitter |
| `groq` | `openai/gpt-oss-20b` | OpenAI-compatible HTTP (`httpx`) | Uses Gemini embeddings | Tested live; no embeddings endpoint; recommended fast chat fallback |
| `openrouter` | `nvidia/nemotron-3.5-lightning:free` | OpenAI-compatible HTTP (`httpx`) | Uses Gemini embeddings | Tested live (`200 OK`); `google/gemma-4-*-it:free` returned upstream `429` on 2026-12-31; `:free` suffix required |

Check active configuration (without exposing keys) at `GET /providers`.

## MCP Server Integration

- **Server:** `mcp-server-fetch` (official Model Context Protocol reference server — free, no API key required)
- **Client:** Native `langchain[mcp]` (`langchain.mcp.MCPAdapter`) over `stdio` using the existing Python 3.12 runtime (`python -m mcp_server_fetch`)
- **Usage from `/ask`:** When a question contains public `http://` or `https://` URL(s), `/ask` dynamically loads MCP tools, calls `fetch` (capped at `MCP_MAX_TOOL_CALLS`, default `2`), blocks localhost/private IPs, and merges the fetched page text with RAG chunks for grounded cited answers (`source_type: "mcp"`). Normal internal-document questions skip MCP completely with zero overhead.
- **Tool call logging:** Every MCP tool call emits a single-line JSON log to stdout with `server_name`, `tool_name`, `url`, `latency_ms`, and `status` (`ok` / `error`).
- **Setup:** Installed automatically via `requirements.txt` when building the Docker image (`docker compose up -d --build`). Check config anytime at `GET /mcp/status`.

## Useful Commands

```bash
# Check container health
docker compose ps

# Follow API logs
docker compose logs -f api

# Run Gemini chat & embedding smoke test
docker compose exec api python -m app.smoke

# Manually run ingestion from local corpus or Google Drive
docker compose exec api python -m app.ingest --source fixture
docker compose exec api python -m app.ingest --source drive

# Index existing PostgreSQL chunks into Qdrant
docker compose exec api python -m app.ingest --vectors-only

# Run full 20-question evaluation and write docs/eval-report.md
make eval

# Run fast retrieval-only hit@5 evaluation
make eval-fast

# Stop all containers
docker compose down
```

## Key API Endpoints

### Public
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health check |
| `GET` | `/seed/status` | Background auto-seed status |
| `GET` | `/mcp/status` | MCP server configuration status |
| `GET` | `/providers` | Active/fallback LLM provider config status (no keys exposed) |
| `POST` | `/auth/signup` | Create user account and issue session |
| `POST` | `/auth/login` | Sign in with email/password and issue session |
| `POST` | `/auth/logout` | Revoke session and clear cookie |
| `GET` | `/auth/google/status` | Check Google OAuth and Drive auth status |
| `GET` | `/auth/google/login` | Start Google OAuth (`?intent=login` or `?intent=drive`) |
| `GET` | `/auth/google/callback` | Google OAuth callback |

### Protected (Session Required — Per-User ACL)
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/auth/me` | Return current signed-in user |
| `GET` | `/documents` | List accessible documents (`source_type` filter) |
| `GET` | `/chunks` | List chunks for an accessible `source_id` (`403` otherwise; optional `page` filter) |
| `POST` | `/ingest` | Ingest from `fixture` or `drive` under current user |
| `POST` | `/sync` | Sync Google Drive (`full=true` to ignore saved cursor) |
| `POST` | `/upload` | Upload and index files scoped to current user |
| `POST` | `/vectors/sync` | Sync existing PostgreSQL chunks to Qdrant |
| `GET` | `/search` | Hybrid search (Qdrant vector + Postgres FTS merged with RRF) |
| `GET` | `/search/keyword` | PostgreSQL full-text search (`plainto_tsquery` + `ts_rank_cd`) |
| `POST` / `GET` | `/ask` | Grounded RAG Q&A with verified citations and refusal |
| `GET` | `/documents/file` | Serve original fixture/upload inline or redirect to Google Drive (ACL-checked) |
| `GET` | `/ops/summary` | Live PostgreSQL `query_logs` metrics and last 50 questions |
