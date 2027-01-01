<div align="center">
  <img src="./companybrain-web/frontend/public/favicon.png" alt="Company Brain Logo" width="84" height="84" />
  <h1>Company Brain</h1>
  <p>
    <strong>Ask your company. Get answers with page-level sources.</strong>
  </p>
  <p>
    <a href="https://company-brain-topaz-one.vercel.app" target="_blank">UI Preview (Vercel)</a>
    ·
    <a href="#rag-architecture">RAG Architecture</a>
    ·
    <a href="#screenshots">Screenshots</a>
    ·
    <a href="#getting-started">Getting Started</a>
    ·
    <a href="#project-structure">Project Structure</a>
  </p>
</div>

---

## Overview

**Company Brain** is a Dockerized full-stack RAG system for querying internal company documents (Google Drive files, local fixture corpus, and manual uploads) with grounded page-level citations, hybrid retrieval, and per-user authentication/ACL.

- **`companybrain-automation`** — Docker Compose stack running **PostgreSQL 18**, **Qdrant**, **FastAPI** (ingestion, auth/ACL, Docling parsing, hybrid retrieval, grounded `/ask`), and the **React + Nginx** frontend (`http://localhost:3000`).
- **`companybrain-web/frontend`** — React 19 + Vite 8 + Tailwind CSS v4 interface connected to FastAPI via `/api` nginx proxy (also deployed separately on Vercel as a static UI preview).

---

## RAG Architecture

End-to-end RAG architecture for **Company Brain**:

![Company Brain RAG Architecture](./docs/images/rag/company-brain-rag-architecture.jpg)

1. **Data Sources** — Ingests documents from **Google Drive API** (`Changes API` cursor sync + Docs/Sheets/Slides export), **Local Corpus (`./corpus`, 21 fixture files)**, and **Manual Upload (`POST /upload`)**.
2. **Extraction & Chunking** — **Docling** (`DocumentConverter` + `HybridChunker` + `MarkdownTableSerializer`, `max_tokens=512`) extracts text, tables, OCR for scanned PDFs, `page`/`pages`, `headings`, SHA-256 `checksum`, and stable `chunk_id`.
3. **Storage & Indexing** — Dual storage across **PostgreSQL 18** (`documents`, `chunks` with `tsvector` + GIN FTS, `sync_state`, `embedding_cache`, `users`, `sessions`) and **Qdrant** (`companybrain_chunks` with Gemini `models/gemini-embedding-001` embeddings and metadata payload indexes).
4. **Auth & Per-User ACL** — Email/password (`scrypt` salted hash) and Google Sign-In issue SHA-256 hashed server-side sessions (`cb_session` HttpOnly cookie or `Authorization: Bearer <token>`). Owner/ACL filtering runs inside PostgreSQL and Qdrant queries **before** the LLM sees any context.
5. **Hybrid Retrieval & Grounded `/ask`** — Combines Qdrant dense search and PostgreSQL full-text search with **Reciprocal Rank Fusion (RRF)**, sends numbered chunks `[1]..[k]` to Gemini (`LLMClient.chat()`), verifies/remaps citations against retrieved chunks, and refuses with `"I do not know"` when context is insufficient.

---

## Key Features

### Authentication & Access Control
- **Sign Up & Sign In (`/login`)** — Email/password accounts with per-user salted `scrypt` password hashes plus Google Sign-In (`GET /auth/google/login?intent=login`, reusing the registered callback URL).
- **Server-Side Sessions** — Stored as SHA-256 hashes in PostgreSQL `sessions` table; supports HttpOnly `cb_session` cookies and `Authorization: Bearer <token>`.
- **Per-User ACL** — Protected routes (`/documents`, `/chunks`, `/upload`, `/ingest`, `/sync`, `/search`, `/search/keyword`, `/ask`, `/vectors/sync`) enforce authentication (`401`) and scope `drive`/`upload` docs strictly to their owner (`403` on cross-user `/chunks` access). Shared `fixture` corpus docs remain readable in fixture mode so a fresh clone works without OAuth.
- **Scoped Upload Deduplication** — Upload `source_id` and SHA-256 duplicate checks are scoped per owner so two users uploading the same file stay isolated.

### Ingestion Pipeline (`companybrain-automation`)
- **21-File Synthetic Corpus (`./corpus`)** — Includes 11 PDFs (including Spanish doc) + 2 scanned PDFs (OCR), 6 DOCX, 1 XLSX, and 1 PPTX.
- **Local & Google Drive Adapters (`app/source_adapter.py`)** — Uniform `SourceAdapter` interface for `LocalFolderAdapter` (`fixture`) and `GoogleDriveAdapter` (`drive`), with extension-based MIME fallback for `.xlsx`, `.pptx`, `.docx`, etc.
- **Idempotent Indexing & Vector Cleanup (`app/ingest.py`, `app/vector_store.py`)** — Checksum comparison skips unchanged files, deletes stale Qdrant vectors when documents are updated or removed, batches Gemini embeddings (`batch_size=25`) with exponential backoff + jitter on HTTP `429`, caches embeddings by content hash in PostgreSQL, and auto-seeds on API startup.

### MCP Integration (`mcp-server-fetch`)
- **Official Free Third-Party Server:** Uses **`mcp-server-fetch`** (no API key required) connected through native **`langchain[mcp]` (`langchain.mcp.MCPAdapter`)** over `stdio` (`python -m mcp_server_fetch`).
- **Safe `/ask` Tool Use:** Public `http(s)` URLs in a question trigger `fetch` (capped at `MCP_MAX_TOOL_CALLS=2`, loopback/private IPs blocked) and merge fetched web text into numbered context with `source_type: "mcp"`; internal doc questions bypass MCP with zero extra latency.
- **Structured Logging:** Logs every MCP tool call as JSON (`server_name`, `tool_name`, `url`, `latency_ms`, `status`). Check status at `GET /mcp/status`.

### Web Interface (`companybrain-web/frontend`)
- **Login / Sign Up (`/login`)** — Glass white modal card supporting Sign In, Create Account toggle, inline error handling, and Google Sign-In.
- **Grounded Q&A (`/ask`)** — Messenger-style chat wired to live `POST /ask` with fixed viewport scrolling (hidden scrollbar inside chat thread), starter question chips, loading indicator, refusal badges, clickable citation chips, and a live **"How this answer was made"** sidebar (`vector_count`, `keyword_count`, `chunks_cited/retrieved`, `model`, `latency_ms`).
- **Cited Passage Modal & Lazy Original Viewer** — Clicking a citation opens instantly showing the cited passage only (no internal IDs/scores in the footer) with an **`Open original ↗`** button that redirects directly to Google Drive, opens the MCP web URL, or serves fixture/uploaded files inline (`GET /documents/file`, jumping to `#page=N` for PDFs) with zero search latency overhead.
- **Documents & Hybrid Search (`/documents`)** — Filterable document registry with chunk inspector modal, Drive/local sync actions, and live **Hybrid Search (RRF)** + PostgreSQL keyword search tabs.
- **Document Upload (`/upload`)** — Drag-and-drop and multi-file upload queue wired to `POST /upload` with per-user checksum deduplication.
- **Operations (`/ops`) & Streamlit Dashboard (`:8501`)** — Live retrieval metrics, `p50` latency, token usage, missing-citation count, provider API/429 counts, and last 50 questions read from PostgreSQL `query_logs`.

---

## API Endpoints

### Public Endpoints
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health check (`{"status": "ok"}`) |
| `GET` | `/seed/status` | Background auto-seed status |
| `GET` | `/mcp/status` | MCP server configuration status (`mcp-server-fetch`) |
| `GET` | `/providers` | Active/fallback LLM provider config status (no keys exposed) |
| `POST` | `/auth/signup` | Create user account (hashed password) and issue session |
| `POST` | `/auth/login` | Authenticate with email/password and issue session |
| `POST` | `/auth/logout` | Revoke session and clear `cb_session` cookie |
| `GET` | `/auth/google/status` | Check Google OAuth configuration and Drive authorization |
| `GET` | `/auth/google/login` | Start Google OAuth (`?intent=login` for sign-in, `?intent=drive` for Drive connector) |
| `GET` | `/auth/google/callback` | Google OAuth callback |

### Protected Endpoints (Session Required — Per-User ACL)
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/auth/me` | Return current authenticated user |
| `GET` | `/documents` | List accessible documents (`source_type` filter) |
| `GET` | `/chunks` | List chunks for an accessible `source_id` (`403` otherwise; optional `page` filter) |
| `POST` | `/ingest` | Ingest from `fixture` or `drive` under current user |
| `POST` | `/sync` | Incremental sync from Google Drive (`full=true` to ignore saved cursor) |
| `POST` | `/upload` | Upload and index files scoped to current user |
| `POST` | `/vectors/sync` | Backfill existing PostgreSQL chunks into Qdrant |
| `GET` | `/search` | Hybrid search (Qdrant vector + PostgreSQL FTS merged with RRF) |
| `GET` | `/search/keyword` | PostgreSQL full-text search (`plainto_tsquery` + `ts_rank_cd`) |
| `POST` / `GET` | `/ask` | Grounded RAG Q&A with verified citations and `"I do not know"` refusal |
| `GET` | `/documents/file` | Serve original fixture/upload inline or redirect to Google Drive (ACL-checked) |
| `GET` | `/ops/summary` | Live PostgreSQL `query_logs` metrics and last 50 questions |

---

## Evaluation Results

Live 20-question full `/ask` run from [`docs/eval-report.md`](./docs/eval-report.md) (`17` answerable + `3` unanswerable, `gemini-3.5-flash-lite`, RRF deduplication enabled):

| Metric | Value | Target | Status |
| --- | --- | --- | --- |
| `hit@5` | `94.1%` (`16/17`) | `>= 70%` | PASS |
| Citation accuracy | `94.1%` (`16/17`) | `>= 80%` | PASS |
| Refusal correctness | `95.0%` (`19/20`) | `>= 80%` | PASS |
| Permission leaks | `0` | `0` | PASS |
| `p50` latency | `2166.4 ms` | Report value | Reported |
| Mean tokens / question | `1356.8` | Report value | Reported |

---

## Screenshots

> Current screenshots below are from the earlier Vercel UI preview; live Docker UI screenshots will be updated in a follow-up commit once captured via Chrome remote debugging.

### 1. Sign In (`/login`)
![Company Brain Login](./docs/images/web/screencapture-company-brain-topaz-one-vercel-app-login-2026-11-27-11_43_20.png)

### 2. Ask the Company Brain (`/ask`)
![Company Brain Ask](./docs/images/web/screencapture-company-brain-topaz-one-vercel-app-ask-2026-11-27-11_42_39.png)

### 3. Document Registry (`/documents`)
![Company Brain Documents](./docs/images/web/screencapture-company-brain-topaz-one-vercel-app-documents-2026-11-27-11_42_54.png)

### 4. Upload a Document (`/upload`)
![Company Brain Upload](./docs/images/web/screencapture-company-brain-topaz-one-vercel-app-upload-2026-11-27-11_43_03.png)

### 5. Operations (`/ops`)
![Company Brain Ops](./docs/images/web/screencapture-company-brain-topaz-one-vercel-app-ops-2026-11-27-11_43_10.png)

---

## Tech Stack

- **Frontend:** React 19, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`), Oxlint, Nginx
- **Backend / RAG API:** Python 3.12, FastAPI, Uvicorn, Pydantic, LangChain (`langchain[mcp]`), `langchain-google-genai` (Gemini `gemini-3.5-flash-lite` + `models/gemini-embedding-001`), Groq (`openai/gpt-oss-20b`), OpenRouter (`nvidia/nemotron-3.5-lightning:free`), `langchain-qdrant`, Docling (`HybridChunker`, `RapidOCR`), `psycopg`, `httpx`, `google-api-python-client`, `mcp-server-fetch`
- **Data Stores:** PostgreSQL 18 (`postgres:18-alpine`), Qdrant (`qdrant/qdrant:v1.20.3`)
- **Containerization:** Docker (multi-stage non-root `api` as `appuser`, pinned `requirements.txt`), Docker Compose (`postgres`, `qdrant`, `api`, `frontend`, `dashboard`)
- **Observability & Evaluation:** Structured JSON logs + PostgreSQL `query_logs`, Streamlit (`http://localhost:8501`), `eval/questions.csv` + `eval/run_eval.py`, [`docs/eval-report.md`](./docs/eval-report.md), [`docs/architecture.md`](./docs/architecture.md)
- **Code Quality & Tooling:** `Makefile` (`up`, `seed`, `eval`, `eval-fast`, `lint`, `logs`, `down`, `reset`), `ruff` (`pyproject.toml`, passing), `oxlint` (`.oxlintrc.json`, passing)

---

## Project Structure

```text
RagBuilder/
├── .gitignore
├── README.md
├── companybrain-web/
│   └── frontend/                    # React + Vite + Tailwind CSS app (served via Nginx in Docker)
│       ├── public/
│       │   └── favicon.png
│       ├── src/
│       │   ├── assets/              # Brand logo (Logo.png)
│       │   ├── components/
│       │   │   ├── common/          # ChunksModal, CitationModal, Toast
│       │   │   ├── layout/          # AppShell, Sidebar, Topbar
│       │   │   └── pages/           # LoginPage, AskPage, DocumentsPage, UploadPage, OpsPage
│       │   ├── data/                # UI constants & fallback preview data
│       │   ├── hooks/               # useSpaRouter, useToast
│       │   ├── utils/               # api.js (FastAPI client with credentials), demoResponder
│       │   ├── App.jsx
│       │   ├── index.css
│       │   └── main.jsx
│       ├── Dockerfile
│       ├── nginx.conf               # /api reverse proxy + no-store index.html
│       ├── index.html
│       ├── package.json
│       ├── vercel.json
│       └── vite.config.js
├── companybrain-automation/         # Docker Compose full stack + FastAPI RAG service
│   ├── app/
│   │   ├── __init__.py
│   │   ├── auth.py                  # scrypt password hashing, session tokens, auth dependency
│   │   ├── db.py                    # PostgreSQL schema, ACL queries, FTS, users/sessions, cache
│   │   ├── ingest.py                # Fixture/Drive/upload ingestion, auto-seed, stale cleanup
│   │   ├── llm_client.py            # Multi-provider client (Gemini, Groq, OpenRouter + fallback)
│   │   ├── main.py                  # FastAPI routes (auth, docs, file, chunks, upload, search, ask, ops)
│   │   ├── mcp_client.py            # MCPAdapter client for mcp-server-fetch + tool call logs
│   │   ├── parser.py                # Docling conversion, HybridChunker, checksums
│   │   ├── qa.py                    # Grounded /ask pipeline with citation verification & refusal
│   │   ├── retriever.py             # Hybrid search + RRF + duplicate-chunk deduplication
│   │   ├── smoke.py                 # Active LLM provider & embedding smoke test
│   │   ├── source_adapter.py        # LocalFolderAdapter, GoogleDriveAdapter, Google OAuth
│   │   └── vector_store.py          # QdrantVectorStore, cached embeddings, ACL filters
│   ├── corpus/                      # 21 synthetic company documents (PDF, DOCX, XLSX, PPTX, OCR)
│   ├── dashboard/                   # 1-page Streamlit ops dashboard (port 8501)
│   │   ├── app.py
│   │   └── Dockerfile
│   ├── eval/
│   │   ├── __init__.py
│   │   ├── questions.csv            # 20 evaluation questions (17 answerable, 3 refuse)
│   │   └── run_eval.py              # hit@5, citation accuracy, refusal, leaks, report generator
│   ├── .dockerignore
│   ├── .env.example
│   ├── .gitignore
│   ├── docker-compose.yml
│   ├── Dockerfile
│   ├── Makefile
│   ├── pyproject.toml               # ruff lint/format config
│   ├── README.md
│   └── requirements.txt
└── docs/
    ├── architecture.md              # System architecture + ADRs
    ├── eval-report.md               # Live evaluation metrics & failure analysis
    └── images/
        ├── rag/                     # RAG architecture diagram
        └── web/                     # Web interface screenshots
```

---

## Getting Started

### Run Full Stack with Docker (Recommended)

1. Copy `.env.example` to `.env` inside `companybrain-automation/` and set your values:

```env
PROVIDER=gemini
FALLBACK_PROVIDER=
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_EMBEDDING_MODEL=models/gemini-embedding-001
GEMINI_API_KEY=your_api_key_here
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

2. Start all services:

```bash
cd companybrain-automation
docker compose up -d --build
```

- **Web App:** `http://localhost:3000` (create an account on `/login` — fixture corpus loads automatically via background seeding!)
- **FastAPI:** `http://localhost:8000` (health check: `GET /health` -> `{"status":"ok"}`)
- **Streamlit Ops Dashboard:** `http://localhost:8501`
- **Qdrant:** `http://localhost:6333`
- **PostgreSQL 18:** `localhost:5432`

### Useful Commands

```bash
# Check container health
docker compose ps

# Follow API logs
docker compose logs -f api

# Run Gemini chat & embedding smoke test
docker compose exec api python -m app.smoke

# Manually run ingestion
docker compose exec api python -m app.ingest --source fixture
docker compose exec api python -m app.ingest --source drive

# Index existing PostgreSQL chunks to Qdrant
docker compose exec api python -m app.ingest --vectors-only

# Stop all containers
docker compose down
```

### Frontend Local Development

```bash
cd companybrain-web/frontend
npm install
npm run dev
```

| Command | Description |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Build the production bundle into `dist/` |
| `npm run preview` | Preview the production build locally |
| `npm run lint` | Run `oxlint` across the frontend source |
