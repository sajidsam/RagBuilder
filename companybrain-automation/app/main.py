from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse

from app.source_adapter import (
    build_oauth_client_config,
    complete_drive_oauth,
    is_drive_authorized,
    start_drive_oauth,
)

app = FastAPI()


@app.get("/health")
def health():
    return {"status": "ok"}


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
        "next_step": "Run: docker compose exec api python -m app.parser --source drive",
    }
