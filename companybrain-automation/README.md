# Company Brain — Automation & RAG

Python RAG pipeline (`app/`) and evaluation suite (`eval/`) running inside Docker with FastAPI, LangChain (Gemini), and Docling.

## Environment Setup

Copy `.env.example` to `.env` inside `companybrain-automation/` and set your `GEMINI_API_KEY` (optional for `/health` and `/parse`, required for Gemini chat/embeddings):

```env
PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=
```

## Run with Docker

From `companybrain-automation/`:

```bash
docker compose up -d --build
```

- Health check: `GET http://localhost:8000/health` -> `{"status":"ok"}`
- Run smoke test inside container:
  ```bash
  docker compose exec api python -m app.smoke
  ```
- View logs: `docker compose logs -f`
- Stop containers: `docker compose down`
