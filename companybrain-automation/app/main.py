from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from app.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_DAYS,
    extract_session_token,
    generate_session_token,
    get_current_user,
    hash_password,
    hash_token,
    new_user_id,
    normalize_email,
    session_expiry,
    verify_password,
)
from app.db import (
    create_session,
    create_user,
    delete_session,
    get_document_by_source_id,
    get_document_chunks,
    get_ops_summary,
    get_user_by_email,
    init_db,
    is_document_accessible,
    keyword_search,
    list_documents,
    upsert_google_user,
)
from app.ingest import (
    DEFAULT_UPLOADS_DIR,
    get_seed_status,
    get_upload_file_path,
    index_existing_chunks_to_qdrant,
    ingest_from_source,
    ingest_uploaded_file,
    start_background_seed,
)
from app.llm_client import get_provider_status
from app.mcp_client import get_mcp_status
from app.qa import answer_question
from app.retriever import hybrid_search
from app.source_adapter import (
    DEFAULT_LOCAL_CORPUS_DIR,
    build_oauth_client_config,
    complete_google_oauth,
    is_drive_authorized,
    start_drive_oauth,
)

DEFAULT_FRONTEND_RETURN_TO = "http://localhost:3000/ask"


def _validate_iso_date(value: str | None, field_name: str) -> str | None:
    if value is None or not value.strip():
        return None
    cleaned = value.strip()
    try:
        return date.fromisoformat(cleaned).isoformat()
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {field_name} format. Use YYYY-MM-DD.",
        ) from exc


def _safe_return_to(raw_url: str | None) -> str:
    if not raw_url:
        return DEFAULT_FRONTEND_RETURN_TO
    parsed = urlparse(raw_url)
    if parsed.scheme in {"http", "https"} and parsed.hostname in {"localhost", "127.0.0.1"}:
        return raw_url
    return DEFAULT_FRONTEND_RETURN_TO


def _serialize_user(user: dict) -> dict:
    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "name": user.get("name") or user["email"].split("@")[0],
        "auth_provider": user["auth_provider"],
    }


def _issue_session(response: Response, user_id: str) -> str:
    token = generate_session_token()
    create_session(hash_token(token), user_id, session_expiry())
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=SESSION_TTL_DAYS * 86400,
        path="/",
    )
    return token


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    start_background_seed()
    yield


app = FastAPI(lifespan=lifespan)


class SignupRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=6)
    name: str = Field(default="")


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    limit: int = Field(default=5, ge=1, le=20)
    mime: str | None = None
    folder: str | None = None
    date_from: str | None = None
    date_to: str | None = None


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


@app.get("/mcp/status")
def mcp_status():
    return get_mcp_status()


@app.get("/providers")
def providers_status():
    return get_provider_status()


@app.get("/ops/summary")
def ops_summary(
    limit: int = Query(default=50, ge=1, le=200),
    _: dict = Depends(get_current_user),
):
    return get_ops_summary(limit=limit)


@app.post("/auth/signup")
def auth_signup(payload: SignupRequest, response: Response):
    init_db()
    email = normalize_email(payload.email)
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if get_user_by_email(email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    name = payload.name.strip() or email.split("@")[0]
    user = create_user(
        user_id=new_user_id(),
        email=email,
        name=name,
        password_hash=hash_password(payload.password),
        auth_provider="local",
    )
    token = _issue_session(response, user["user_id"])
    return {"user": _serialize_user(user), "token": token}


@app.post("/auth/login")
def auth_login(payload: LoginRequest, response: Response):
    init_db()
    email = normalize_email(payload.email)
    user = get_user_by_email(email, include_password=True)
    if not user or not verify_password(payload.password, user.get("password_hash")):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = _issue_session(response, user["user_id"])
    return {"user": _serialize_user(user), "token": token}


@app.post("/auth/logout")
def auth_logout(request: Request, response: Response):
    token = extract_session_token(request)
    if token:
        delete_session(hash_token(token))
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"status": "signed_out"}


@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)):
    return {"user": _serialize_user(current_user)}


@app.get("/auth/google/status")
def google_auth_status():
    return {
        "oauth_configured": build_oauth_client_config() is not None,
        "drive_authorized": is_drive_authorized(),
    }


@app.get("/auth/google/login")
def google_auth_login(
    intent: str = Query(default="drive"),
    return_to: str | None = Query(default=None),
):
    safe_return = _safe_return_to(return_to) if intent == "login" else None
    try:
        auth_url, _ = start_drive_oauth(intent=intent, return_to=safe_return)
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
        result = complete_google_oauth(state=state, code=code)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if result["intent"] == "login":
        init_db()
        profile = result["profile"]
        email = normalize_email(profile.get("email") or "")
        google_sub = str(profile.get("sub") or "")
        if not email or not google_sub:
            raise HTTPException(status_code=400, detail="Google profile missing email or sub.")
        name = str(profile.get("name") or email.split("@")[0]).strip()
        user = upsert_google_user(
            user_id=new_user_id(),
            email=email,
            name=name,
            google_sub=google_sub,
        )
        redirect = RedirectResponse(url=_safe_return_to(result.get("return_to")))
        _issue_session(redirect, user["user_id"])
        return redirect

    return {
        "status": "authorized",
        "token_file": result["token_file"],
        "next_step": "Run: docker compose exec api python -m app.ingest --source drive",
    }


@app.get("/documents")
def get_documents(
    source_type: str | None = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    return {
        "documents": list_documents(
            owner=current_user["email"],
            source_type=source_type,
            include_fixture=True,
        )
    }


@app.get("/documents/file")
def open_original_document(
    source_id: str = Query(..., min_length=1),
    current_user: dict = Depends(get_current_user),
):
    if not is_document_accessible(
        source_id=source_id,
        owner=current_user["email"],
        include_fixture=True,
    ):
        raise HTTPException(status_code=403, detail="No access to this document.")

    doc = get_document_by_source_id(source_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    source_type = doc.get("source_type")
    if source_type == "drive":
        drive_file_id = doc.get("drive_file_id")
        if not drive_file_id:
            raise HTTPException(status_code=404, detail="Drive file ID not found.")
        return RedirectResponse(url=f"https://drive.google.com/file/d/{drive_file_id}/view")

    if source_type == "fixture":
        root_dir = DEFAULT_LOCAL_CORPUS_DIR.resolve()
        target_path = (root_dir / doc["path"]).resolve()
        if not target_path.is_relative_to(root_dir) or not target_path.is_file():
            raise HTTPException(status_code=404, detail="Original fixture file not found.")
        return FileResponse(
            path=target_path,
            media_type=doc.get("mime") or "application/octet-stream",
            filename=target_path.name,
            content_disposition_type="inline",
        )

    if source_type == "upload":
        uploads_root = DEFAULT_UPLOADS_DIR.resolve()
        filename = Path(doc["path"]).name
        target_path = get_upload_file_path(
            owner=doc["owner"],
            checksum=doc["checksum"],
            filename=filename,
        ).resolve()
        if not target_path.is_relative_to(uploads_root) or not target_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Original uploaded file is not stored for this document.",
            )
        return FileResponse(
            path=target_path,
            media_type=doc.get("mime") or "application/octet-stream",
            filename=filename,
            content_disposition_type="inline",
        )

    raise HTTPException(status_code=404, detail="Unsupported document source type.")


@app.get("/chunks")
def get_chunks(
    source_id: str = Query(..., min_length=1),
    page: int | None = Query(default=None, ge=1),
    current_user: dict = Depends(get_current_user),
):
    if not is_document_accessible(
        source_id=source_id,
        owner=current_user["email"],
        include_fixture=True,
    ):
        raise HTTPException(status_code=403, detail="No access to this document.")
    return {
        "source_id": source_id,
        "chunks": get_document_chunks(source_id=source_id, page=page),
    }


@app.post("/ingest")
def trigger_ingest(
    source: str | None = Query(default=None),
    folder_id: str | None = Query(default=None),
    full: bool = Query(default=False),
    current_user: dict = Depends(get_current_user),
):
    try:
        return ingest_from_source(
            source=source,
            folder_id=folder_id,
            owner=current_user["email"],
            use_saved_cursor=not full,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/sync")
def trigger_sync(
    source: str = Query(default="drive"),
    folder_id: str | None = Query(default=None),
    full: bool = Query(default=False),
    current_user: dict = Depends(get_current_user),
):
    try:
        return ingest_from_source(
            source=source,
            folder_id=folder_id,
            owner=current_user["email"],
            use_saved_cursor=not full,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/upload")
async def upload_documents(
    files: list[UploadFile] = File(...),
    current_user: dict = Depends(get_current_user),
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
                owner=current_user["email"],
            )
        )
    return {"results": results}


@app.post("/ask")
def ask_post(
    payload: AskRequest,
    current_user: dict = Depends(get_current_user),
):
    date_from = _validate_iso_date(payload.date_from, "date_from")
    date_to = _validate_iso_date(payload.date_to, "date_to")
    try:
        return answer_question(
            question=payload.question,
            limit=payload.limit,
            owner=current_user["email"],
            mime=payload.mime,
            folder=payload.folder,
            date_from=date_from,
            date_to=date_to,
            include_fixture=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/ask")
def ask_get(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=5, ge=1, le=20),
    mime: str | None = Query(default=None),
    folder: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    valid_from = _validate_iso_date(date_from, "date_from")
    valid_to = _validate_iso_date(date_to, "date_to")
    try:
        return answer_question(
            question=q,
            limit=limit,
            owner=current_user["email"],
            mime=mime,
            folder=folder,
            date_from=valid_from,
            date_to=valid_to,
            include_fixture=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/search")
def search_hybrid(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=5, ge=1, le=50),
    mime: str | None = Query(default=None),
    folder: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    valid_from = _validate_iso_date(date_from, "date_from")
    valid_to = _validate_iso_date(date_to, "date_to")
    return hybrid_search(
        query=q,
        limit=limit,
        owner=current_user["email"],
        mime=mime,
        folder=folder,
        date_from=valid_from,
        date_to=valid_to,
        include_fixture=True,
    )


@app.post("/vectors/sync")
def sync_vectors(_: dict = Depends(get_current_user)):
    try:
        return index_existing_chunks_to_qdrant()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/search/keyword")
def search_keyword(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=10, ge=1, le=50),
    mime: str | None = Query(default=None),
    folder: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    valid_from = _validate_iso_date(date_from, "date_from")
    valid_to = _validate_iso_date(date_to, "date_to")
    return {
        "query": q,
        "results": keyword_search(
            query=q,
            limit=limit,
            owner=current_user["email"],
            mime=mime,
            folder=folder,
            date_from=valid_from,
            date_to=valid_to,
            include_fixture=True,
        ),
    }
