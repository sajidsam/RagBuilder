# Company Brain — Automation & RAG Stack

Dockerized full-stack RAG pipeline and web UI for **Company Brain**, running PostgreSQL 18, Qdrant, FastAPI + LangChain (Gemini) + Docling, and the React frontend via Docker Compose.

## Environment Setup

Copy `.env.example` to `.env` inside `companybrain-automation/` and fill in your values:

```env
PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_gemini_api_key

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
```

## Run with Docker

From `companybrain-automation/`:

```bash
docker compose up -d --build
```

Services started by Compose:

- **Frontend (`frontend`)**: `http://localhost:3000`
- **FastAPI (`api`)**: `http://localhost:8000` (health check: `GET /health` -> `{"status":"ok"}`)
- **PostgreSQL 18 (`postgres`)**: `localhost:5432` (`documents`, `chunks` with `tsvector` FTS, `sync_state`, `embedding_cache`, `users`, `sessions`)
- **Qdrant (`qdrant`)**: `http://localhost:6333` (vector store for Gemini `models/gemini-embedding-001` embeddings)

On startup, FastAPI initializes the database schema and runs background auto-seeding from `./corpus` when `documents` is empty (or syncs vectors if chunks exist without Qdrant points).

## Authentication & ACL

- Email/password accounts use per-user salted `scrypt` password hashes (`app/auth.py`).
- Sessions are stored as SHA-256 hashes in PostgreSQL (`sessions`) and accepted via HttpOnly `cb_session` cookie or `Authorization: Bearer <token>`.
- Google Sign-In uses `GET /auth/google/login?intent=login` (reusing the registered callback URI `http://localhost:8000/auth/google/callback`); Drive connector authorization uses `?intent=drive`.
- Protected routes derive `owner` from the active session and filter PostgreSQL + Qdrant queries before the LLM sees context (`fixture` corpus remains readable in fixture mode; `drive` and `upload` docs are strictly isolated per owner).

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

# Stop all containers
docker compose down
```

## Key API Endpoints

### Public
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health check |
| `GET` | `/seed/status` | Background auto-seed status |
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
