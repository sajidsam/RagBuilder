# Company Brain — Automation & RAG

Python RAG pipeline (`app/`) and evaluation suite (`eval/`) built with FastAPI and LangChain.

## Local Python Setup

From the repository root (using the shared `.venv`):

```bash
pip install -r companybrain-automation/requirements.txt
```

Copy `.env.example` to `.env` inside `companybrain-automation/` before adding local API keys.

## Docker Setup

From `companybrain-automation/`:

```bash
docker compose up -d --build
```

- API health check: `http://localhost:8000/health`
- View logs: `docker compose logs -f`
- Stop containers: `docker compose down`
