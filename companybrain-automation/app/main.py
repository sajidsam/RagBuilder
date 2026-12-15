from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.db import get_document_chunks, init_db, keyword_search, list_documents
from app.ingest import (
    get_seed_status,
    index_existing_chunks_to_qdrant,
    ingest_from_source,
    ingest_uploaded_file,
    start_background_seed,
)
from app.qa import answer_question
from app.retriever import hybrid_search
from app.source_adapter import (
    build_oauth_client_config,
    complete_drive_oauth,
    is_drive_authorized,
    start_drive_oauth,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    start_background_seed()
    yield


app = FastAPI(lifespan=lifespan)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    limit: int = Field(default=5, ge=1, le=20)
    owner: str | None = None
    mime: str | None = None
    folder: str | None = None

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/seed/status")
def seed_status():
    return get_seed_status()


@app.get("/auth/google/status")
def google_auth_status():
    return {
        "oauth_configured": build_oauth_client_config() is not None,
        "drive_authorized": is_drive_authorized(),
    }


@app.get("/auth/google/login")
def google_auth_login():
    try:
        auth_url, _ = start_drive_oauth()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RedirectResponse(url=auth_url)


@app.get("/auth/google/callback")
def google_auth_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        raise HTTPException(status_code=400, detail=f"Google OAuth error: {error}")
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing code or state parameter.")
    try:
        token_path = complete_drive_oauth(state=state, code=code)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "status": "authorized",
        "token_file": str(token_path),
        "next_step": "Run: docker compose exec api python -m app.ingest --source drive",
    }


@app.get("/documents")
def get_documents(
    owner: str | None = Query(default=None),
    source_type: str | None = Query(default=None),
):
    return {"documents": list_documents(owner=owner, source_type=source_type)}


@app.get("/chunks")
def get_chunks(
    source_id: str = Query(..., min_length=1),
    page: int | None = Query(default=None, ge=1),
):
    return {
        "source_id": source_id,
        "chunks": get_document_chunks(source_id=source_id, page=page),
    }


@app.post("/ingest")
def trigger_ingest(
    source: str | None = Query(default=None),
    folder_id: str | None = Query(default=None),
    owner: str = Query(default="default"),
    full: bool = Query(default=False),
):
    try:
        return ingest_from_source(
            source=source,
            folder_id=folder_id,
            owner=owner,
            use_saved_cursor=not full,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/sync")
def trigger_sync(
    source: str = Query(default="drive"),
    folder_id: str | None = Query(default=None),
    owner: str = Query(default="default"),
    full: bool = Query(default=False),
):
    try:
        return ingest_from_source(
            source=source,
            folder_id=folder_id,
            owner=owner,
            use_saved_cursor=not full,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/upload")
async def upload_documents(
    files: list[UploadFile] = File(...),
    owner: str = Form(default="default"),
):
    results = []
    for upload in files:
        content = await upload.read()
        if not content:
            continue
        results.append(
            ingest_uploaded_file(
                filename=upload.filename or "document.bin",
                content=content,
                content_type=upload.content_type or "",
                owner=owner,
            )
        )
    return {"results": results}


@app.post("/ask")
def ask_post(payload: AskRequest):
    try:
        return answer_question(
            question=payload.question,
            limit=payload.limit,
            owner=payload.owner,
            mime=payload.mime,
            folder=payload.folder,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/ask")
def ask_get(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=5, ge=1, le=20),
    owner: str | None = Query(default=None),
    mime: str | None = Query(default=None),
    folder: str | None = Query(default=None),
):
    try:
        return answer_question(
            question=q,
            limit=limit,
            owner=owner,
            mime=mime,
            folder=folder,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/search")
def search_hybrid(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=5, ge=1, le=50),
    owner: str | None = Query(default=None),
    mime: str | None = Query(default=None),
    folder: str | None = Query(default=None),
):
    return hybrid_search(
        query=q,
        limit=limit,
        owner=owner,
        mime=mime,
        folder=folder,
    )


@app.post("/vectors/sync")
def sync_vectors():
    try:
        return index_existing_chunks_to_qdrant()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/search/keyword")
def search_keyword(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=10, ge=1, le=50),
    owner: str | None = Query(default=None),
    mime: str | None = Query(default=None),
    folder: str | None = Query(default=None),
):
    return {
        "query": q,
        "results": keyword_search(
            query=q,
            limit=limit,
            owner=owner,
            mime=mime,
            folder=folder,
        ),
    }
