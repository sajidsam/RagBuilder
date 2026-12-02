# Company Brain — Automation & RAG

Python RAG pipeline (`app/`) and evaluation suite (`eval/`) built with FastAPI and LangChain.

## Environment Setup

Copy `.env.example` to `.env` inside `companybrain-automation/` and set `GEMINI_API_KEY`:

```env
PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=
```

## Local Python Setup

From the repository root (using the shared `.venv`):

```powershell
pip install -r companybrain-automation/requirements.txt
cd companybrain-automation
python -m app.smoke
uvicorn app.main:app --reload --port 8000
```

## Docker Setup

From `companybrain-automation/`:

```bash
docker compose up -d --build
```

- API health check: `http://localhost:8000/health` (`{"status":"ok"}`)
- View logs: `docker compose logs -f`
- Stop containers: `docker compose down`
