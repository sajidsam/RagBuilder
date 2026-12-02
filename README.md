<div align="center">
  <img src="./companybrain-web/frontend/public/favicon.png" alt="Company Brain Logo" width="84" height="84" />
  <h1>Company Brain</h1>
  <p>
    <strong>Ask your company. Get answers with page-level sources.</strong>
  </p>
  <p>
    <a href="https://company-brain-topaz-one.vercel.app" target="_blank">Live Demo</a>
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

**Company Brain** is a workspace interface and RAG system for querying internal company documents (Drive files, manual uploads, and fixtures) with grounded, page-level citations and retrieval observability.

- **`companybrain-web/frontend`** — Interactive React + Vite + Tailwind CSS demo interface deployed on Vercel (currently backed by static demo data in `src/data/demoData.js`).
- **`companybrain-automation`** — Dockerized FastAPI + LangChain service with Google Gemini chat and embedding integration (`LLMClient`), smoke tests, and health-check endpoint (`GET /health`).
- **`companybrain-web/backend`** — Placeholder for the upcoming web backend API.

---

## Key Features

### Web Interface (`companybrain-web/frontend`)
- **Demo Authentication (`/login`)** — Split-screen sign-in flow supporting email/password and Google demo login.
- **Conversational Q&A with Citations (`/ask`)** — Interactive chat interface with clickable inline source chips (e.g. *Travel and Expense Policy p.4*, *Finance Approval Matrix p.2*) that open a source-page modal with highlighted bounding boxes, plus a **How this answer was made** retrieval breakdown panel.
- **Document Registry (`/documents`)** — Filterable table of indexed files by name, owner, or type (`PDF`, `XLSX`, `DOCX`, `PDF scan`, `PPTX`), showing page count, source (`drive`, `upload`, `fixture`), update date, and status.
- **Document Upload (`/upload`)** — Drag-and-drop and file-picker upload queue with simulated extraction progress and toast notifications.
- **Operations Dashboard (`/ops`)** — Retrieval quality and latency KPIs (`Hit@5`, `Citation accuracy`, `Refusals correct`, `P50 latency`) alongside a recent questions log.

### Automation & RAG Service (`companybrain-automation`)
- **FastAPI Service (`app/main.py`)** — Exposes `GET /health` returning `{"status": "ok"}`, served via Uvicorn with Docker health checks.
- **LangChain + Gemini Client (`app/llm_client.py`)** — Unified `LLMClient` wrapping chat (`gemini-3.5-flash-lite` default, configurable via `GEMINI_MODEL`) and embeddings (`models/gemini-embedding-001`), with explicit `.env` loading and request timeouts.
- **Smoke Test (`app/smoke.py`)** — End-to-end verification for Gemini chat replies and 3072-dimension embedding generation.
- **Docker Support (`Dockerfile`, `docker-compose.yml`)** — `python:3.12-slim` container with live-reload bind mounts for `app/` and `eval/`.

---

## Screenshots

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

- **Frontend:** React 19, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`), Oxlint
- **Automation / RAG API:** Python 3.12, FastAPI, Uvicorn, LangChain, `langchain-google-genai` (Gemini), `python-dotenv`
- **Containerization & Hosting:** Docker, Docker Compose, Vercel ([company-brain-topaz-one.vercel.app](https://company-brain-topaz-one.vercel.app))

---

## Project Structure

```text
RagBuilder/
├── .gitignore
├── README.md
├── companybrain-web/
│   ├── backend/                     # Web backend API (upcoming)
│   │   ├── .env.example
│   │   └── README.md
│   └── frontend/                    # React + Vite + Tailwind CSS app
│       ├── public/
│       │   └── favicon.png
│       ├── src/
│       │   ├── assets/              # Brand logo (Logo.png)
│       │   ├── components/
│       │   │   ├── common/          # CitationModal, Toast
│       │   │   ├── layout/          # AppShell, Sidebar, Topbar
│       │   │   └── pages/           # LoginPage, AskPage, DocumentsPage, UploadPage, OpsPage
│       │   ├── data/                # Static demo data & citations
│       │   ├── hooks/               # useSpaRouter, useToast
│       │   ├── utils/               # demoResponder
│       │   ├── App.jsx
│       │   ├── index.css
│       │   └── main.jsx
│       ├── index.html
│       ├── package.json
│       ├── vercel.json              # SPA route rewrites
│       └── vite.config.js
├── companybrain-automation/         # Python FastAPI + LangChain RAG service
│   ├── app/
│   │   ├── __init__.py
│   │   ├── llm_client.py            # Gemini chat & embeddings wrapper
│   │   ├── main.py                  # FastAPI app (/health)
│   │   └── smoke.py                 # Gemini chat & embedding smoke test
│   ├── eval/
│   │   └── __init__.py
│   ├── .dockerignore
│   ├── .env.example
│   ├── docker-compose.yml
│   ├── Dockerfile
│   ├── README.md
│   └── requirements.txt
└── docs/
    └── images/
        ├── rag/
        └── web/                     # Web interface screenshots
```

---

## Getting Started

### Frontend

- Node.js (v18+ recommended; built with v22)
- npm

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

### Automation / RAG Service

1. Create a `.env` file from `.env.example` inside `companybrain-automation/` and set your `GEMINI_API_KEY`:

```env
PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_api_key_here
```

2. **Run with Docker (recommended):**

```bash
cd companybrain-automation
docker compose up -d --build
```

- Health check: `http://localhost:8000/health` -> `{"status":"ok"}`
- View logs: `docker compose logs -f`
- Stop service: `docker compose down`

3. **Or run locally with Python (`.venv`):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r companybrain-automation\requirements.txt

cd companybrain-automation
python -m app.smoke                           # Verify Gemini chat & embeddings
uvicorn app.main:app --reload --port 8000     # Start FastAPI server
```
