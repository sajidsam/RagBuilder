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
- **PostgreSQL 18 (`postgres`)**: `localhost:5432` (document registry, chunks with `tsvector` full-text search, `sync_state`, and `embedding_cache`)
- **Qdrant (`qdrant`)**: `http://localhost:6333` (vector store for Gemini `models/gemini-embedding-001` embeddings)

On startup, FastAPI initializes the database schema and runs background auto-seeding from `./corpus` when `documents` is empty (or syncs vectors if chunks exist without Qdrant points).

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

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health check |
| `GET` | `/seed/status` | Background auto-seed status |
| `GET` | `/documents` | List indexed documents (`owner`, `source_type` filters) |
| `GET` | `/chunks` | List chunks for a `source_id` (optional `page` filter) |
| `POST` | `/ingest` | Ingest from `fixture` or `drive` |
| `POST` | `/sync` | Sync Google Drive (`full=true` to ignore saved cursor) |
| `POST` | `/upload` | Upload and index files directly |
| `POST` | `/vectors/sync` | Sync existing PostgreSQL chunks to Qdrant |
| `GET` | `/search` | Hybrid search (Qdrant vector + Postgres FTS merged with RRF) |
| `GET` | `/search/keyword` | PostgreSQL full-text search (`plainto_tsquery` + `ts_rank`) |
| `GET` | `/auth/google/status` | Check Google Drive OAuth status |
| `GET` | `/auth/google/login` | Start Google Drive OAuth flow |
| `GET` | `/auth/google/callback` | Google Drive OAuth callback |
