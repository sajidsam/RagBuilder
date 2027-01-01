import io
import json
import mimetypes
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow, InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

_CONTAINER_CORPUS_DIR = Path("/app/corpus")
DEFAULT_LOCAL_CORPUS_DIR = (
    _CONTAINER_CORPUS_DIR
    if _CONTAINER_CORPUS_DIR.exists()
    else Path(__file__).resolve().parent.parent / "corpus"
)

_CONTAINER_GDRIVE_CACHE = Path("/app/gdrive_cache")
DEFAULT_GDRIVE_CACHE_DIR = (
    _CONTAINER_GDRIVE_CACHE
    if _CONTAINER_GDRIVE_CACHE.parent.exists() and Path("/app").exists()
    else Path(__file__).resolve().parent.parent / "gdrive_cache"
)

_CONTAINER_CREDENTIALS_DIR = Path("/app/credentials")
DEFAULT_CREDENTIALS_DIR = (
    _CONTAINER_CREDENTIALS_DIR
    if Path("/app").exists()
    else Path(__file__).resolve().parent.parent / "credentials"
)
DEFAULT_GDRIVE_TOKEN_FILE = DEFAULT_CREDENTIALS_DIR / "token.json"

DEFAULT_GDRIVE_FOLDER_ID = "1qe1CAk49kNRosyvs9btVcRseQhKJDQrx"
DEFAULT_REDIRECT_URI = "http://localhost:8000/auth/google/callback"
DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
]
LOGIN_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".pptx",
    ".xlsx",
    ".md",
    ".txt",
    ".html",
    ".csv",
    ".png",
    ".jpg",
    ".jpeg",
    ".tiff",
    ".bmp",
    ".webp",
}

_EXTENSION_MIME_MAP: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".html": "text/html",
    ".csv": "text/csv",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
}

GOOGLE_FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_EXPORT_MIME_MAP: dict[str, tuple[str, str]] = {
    "application/vnd.google-apps.document": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".docx",
    ),
    "application/vnd.google-apps.spreadsheet": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xlsx",
    ),
    "application/vnd.google-apps.presentation": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".pptx",
    ),
}

_pending_oauth_flows: dict[str, dict] = {}


def _resolve_token_file() -> Path:
    token_env = os.getenv("GDRIVE_TOKEN_FILE", "").strip()
    return Path(token_env) if token_env else DEFAULT_GDRIVE_TOKEN_FILE


def _resolve_credentials_file() -> Path | None:
    creds_env = os.getenv("GDRIVE_CREDENTIALS_FILE", "").strip()
    return Path(creds_env) if creds_env else None


def _resolve_redirect_uri() -> str:
    return (
        os.getenv("GOOGLE_DRIVE_REDIRECT_URI")
        or os.getenv("GOOGLE_REDIRECT_URI")
        or DEFAULT_REDIRECT_URI
    ).strip()


def build_oauth_client_config() -> dict | None:
    client_id = (
        os.getenv("GOOGLE_DRIVE_CLIENT_ID")
        or os.getenv("GOOGLE_CLIENT_ID")
        or os.getenv("GOOGLE_DIRVE_CLIENT_ID")
        or ""
    ).strip()
    client_secret = (
        os.getenv("GOOGLE_DRIVE_CLIENT_SECRET") or os.getenv("GOOGLE_CLIENT_SECRET") or ""
    ).strip()
    if not client_id or not client_secret:
        return None
    redirect_uri = _resolve_redirect_uri()
    return {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }


def _create_oauth_flow(
    redirect_uri: str | None = None,
    scopes: list[str] | None = None,
) -> Flow:
    resolved_redirect = redirect_uri or _resolve_redirect_uri()
    selected_scopes = scopes or DRIVE_SCOPES
    creds_file = _resolve_credentials_file()
    if creds_file and creds_file.exists():
        raw = json.loads(creds_file.read_text(encoding="utf-8"))
        if raw.get("type") != "service_account":
            return Flow.from_client_secrets_file(
                str(creds_file),
                scopes=selected_scopes,
                redirect_uri=resolved_redirect,
            )

    client_config = build_oauth_client_config()
    if client_config is None:
        raise RuntimeError(
            "Missing Google OAuth client credentials. Set GOOGLE_DRIVE_CLIENT_ID and "
            "GOOGLE_DRIVE_CLIENT_SECRET in .env or provide credentials.json."
        )
    return Flow.from_client_config(
        client_config,
        scopes=selected_scopes,
        redirect_uri=resolved_redirect,
    )


def save_credentials_token(creds: Credentials, token_file: Path | None = None) -> Path:
    target = token_file or _resolve_token_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(creds.to_json(), encoding="utf-8")
    return target


def start_drive_oauth(
    redirect_uri: str | None = None,
    intent: str = "drive",
    return_to: str | None = None,
) -> tuple[str, str]:
    normalized_intent = "login" if intent == "login" else "drive"
    scopes = LOGIN_SCOPES if normalized_intent == "login" else DRIVE_SCOPES
    flow = _create_oauth_flow(redirect_uri=redirect_uri, scopes=scopes)
    kwargs = {
        "include_granted_scopes": "true",
    }
    if normalized_intent == "drive":
        kwargs["access_type"] = "offline"
        kwargs["prompt"] = "consent"
    else:
        kwargs["prompt"] = "select_account"
    auth_url, state = flow.authorization_url(**kwargs)
    _pending_oauth_flows[state] = {
        "flow": flow,
        "intent": normalized_intent,
        "return_to": return_to,
    }
    return auth_url, state


def complete_google_oauth(state: str, code: str) -> dict:
    entry = _pending_oauth_flows.pop(state, None)
    if entry is None:
        raise ValueError("Invalid or expired OAuth state. Start login again.")
    flow: Flow = entry["flow"]
    flow.fetch_token(code=code)
    intent = entry["intent"]
    if intent == "login":
        resp = httpx.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {flow.credentials.token}"},
            timeout=15.0,
        )
        resp.raise_for_status()
        profile = resp.json()
        return {
            "intent": "login",
            "return_to": entry.get("return_to"),
            "profile": profile,
        }
    token_path = save_credentials_token(flow.credentials)
    return {
        "intent": "drive",
        "token_file": str(token_path),
    }


def complete_drive_oauth(state: str, code: str) -> Path:
    result = complete_google_oauth(state=state, code=code)
    return Path(result["token_file"])


def is_drive_authorized() -> bool:
    token_file = _resolve_token_file()
    if token_file.exists():
        return True
    creds_file = _resolve_credentials_file()
    if creds_file and creds_file.exists():
        raw = json.loads(creds_file.read_text(encoding="utf-8"))
        return raw.get("type") == "service_account"
    return False


@dataclass
class SourceDocument:
    source_id: str
    drive_file_id: str | None
    source_type: Literal["fixture", "drive"]
    path: str
    mime: str
    owner: str
    acl: list[str]
    revision: str
    modified_time: str


class SourceAdapter(ABC):
    source_type: Literal["fixture", "drive"]

    @abstractmethod
    def list_files(self) -> list[SourceDocument]:
        raise NotImplementedError

    @abstractmethod
    def fetch_file(self, doc: SourceDocument, dest_dir: Path | None = None) -> Path:
        raise NotImplementedError

    @abstractmethod
    def get_changes(
        self, cursor: str | None = None
    ) -> tuple[list[SourceDocument], list[str], str | None]:
        raise NotImplementedError


class LocalFolderAdapter(SourceAdapter):
    source_type: Literal["fixture", "drive"] = "fixture"

    def __init__(
        self,
        root_dir: Path = DEFAULT_LOCAL_CORPUS_DIR,
        owner: str = "fixture",
        acl: list[str] | None = None,
    ):
        self.root_dir = Path(root_dir)
        self.owner = owner
        self.acl = acl or [owner]

    def _to_source_document(self, file_path: Path) -> SourceDocument:
        rel_path = file_path.relative_to(self.root_dir).as_posix()
        stat = file_path.stat()
        mime = (
            mimetypes.guess_type(file_path.name)[0]
            or _EXTENSION_MIME_MAP.get(file_path.suffix.lower())
            or "application/octet-stream"
        )
        return SourceDocument(
            source_id=f"fixture:{rel_path}",
            drive_file_id=None,
            source_type="fixture",
            path=rel_path,
            mime=mime,
            owner=self.owner,
            acl=list(self.acl),
            revision=f"{stat.st_mtime_ns}:{stat.st_size}",
            modified_time=str(stat.st_mtime_ns),
        )

    def list_files(self) -> list[SourceDocument]:
        if not self.root_dir.exists():
            return []
        files = [
            f
            for f in sorted(self.root_dir.rglob("*"))
            if f.is_file()
            and not f.name.startswith((".", "~"))
            and f.suffix.lower() in SUPPORTED_EXTENSIONS
        ]
        return [self._to_source_document(f) for f in files]

    def fetch_file(self, doc: SourceDocument, dest_dir: Path | None = None) -> Path:
        return self.root_dir / doc.path

    def get_changes(
        self, cursor: str | None = None
    ) -> tuple[list[SourceDocument], list[str], str | None]:
        docs = self.list_files()
        if not docs:
            return [], [], cursor
        latest = str(max(int(d.modified_time) for d in docs))
        if cursor is None:
            return docs, [], latest
        changed = [d for d in docs if int(d.modified_time) > int(cursor)]
        return changed, [], latest


class GoogleDriveAdapter(SourceAdapter):
    source_type: Literal["fixture", "drive"] = "drive"

    def __init__(
        self,
        folder_id: str = DEFAULT_GDRIVE_FOLDER_ID,
        credentials: Credentials | None = None,
        credentials_file: Path | None = None,
        token_file: Path | None = None,
        cache_dir: Path = DEFAULT_GDRIVE_CACHE_DIR,
        owner: str = "drive",
        acl: list[str] | None = None,
    ):
        self.folder_id = folder_id
        self._credentials = credentials
        self.credentials_file = credentials_file
        self.token_file = token_file or _resolve_token_file()
        self.cache_dir = Path(cache_dir)
        self.owner = owner
        self.acl = acl
        self._service = None

    def _load_credentials(self) -> Credentials:
        if self._credentials is not None:
            if self._credentials.expired and self._credentials.refresh_token:
                self._credentials.refresh(Request())
            return self._credentials

        if self.token_file and self.token_file.exists():
            creds = Credentials.from_authorized_user_file(
                str(self.token_file),
                scopes=DRIVE_SCOPES,
            )
            if creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                    save_credentials_token(creds, self.token_file)
                except (RefreshError, OSError) as exc:
                    try:
                        self.token_file.unlink(missing_ok=True)
                    except OSError:
                        pass
                    raise RuntimeError(
                        "Google Drive session expired. Please re-authorize at http://localhost:8000/auth/google/login"
                    ) from exc
            if creds.valid:
                return creds

        if self.credentials_file and self.credentials_file.exists():
            raw = json.loads(self.credentials_file.read_text(encoding="utf-8"))
            if raw.get("type") == "service_account":
                return service_account.Credentials.from_service_account_file(
                    str(self.credentials_file),
                    scopes=DRIVE_SCOPES,
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(self.credentials_file),
                scopes=DRIVE_SCOPES,
            )
            creds = flow.run_local_server(port=0)
            save_credentials_token(creds, self.token_file)
            return creds

        if build_oauth_client_config() is not None:
            raise RuntimeError(
                "Google Drive is not authorized yet. Open http://localhost:8000/auth/google/login "
                "in your browser once to grant access and save token.json."
            )

        raise FileNotFoundError(
            "Google Drive credentials not found. Set GOOGLE_DRIVE_CLIENT_ID and "
            "GOOGLE_DRIVE_CLIENT_SECRET in .env or provide credentials.json."
        )

    def _get_service(self):
        if self._service is None:
            creds = self._load_credentials()
            self._service = build("drive", "v3", credentials=creds, cache_discovery=False)
        return self._service

    def _is_supported_item(self, name: str, mime: str) -> bool:
        if mime in GOOGLE_EXPORT_MIME_MAP:
            return True
        return Path(name).suffix.lower() in SUPPORTED_EXTENSIONS

    def _to_source_document(self, item: dict, prefix: str) -> SourceDocument:
        file_id = item["id"]
        name = item["name"]
        mime = item.get("mimeType", "application/octet-stream")
        if mime in GOOGLE_EXPORT_MIME_MAP:
            _, ext = GOOGLE_EXPORT_MIME_MAP[mime]
            if not name.lower().endswith(ext):
                name = f"{name}{ext}"
        rel_path = f"{prefix}/{name}" if prefix else name
        owners = item.get("owners") or []
        doc_owner = owners[0].get("emailAddress", self.owner) if owners else self.owner
        revision = str(
            item.get("headRevisionId") or item.get("version") or item.get("modifiedTime") or "1"
        )
        return SourceDocument(
            source_id=f"drive:{file_id}",
            drive_file_id=file_id,
            source_type="drive",
            path=rel_path,
            mime=mime,
            owner=doc_owner,
            acl=list(self.acl or [doc_owner]),
            revision=revision,
            modified_time=item.get("modifiedTime", ""),
        )

    def _list_folder_children(self, folder_id: str) -> list[dict]:
        service = self._get_service()
        items: list[dict] = []
        page_token: str | None = None
        while True:
            resp = (
                service.files()
                .list(
                    q=f"'{folder_id}' in parents and trashed = false",
                    fields=(
                        "nextPageToken, files(id, name, mimeType, modifiedTime, "
                        "version, headRevisionId, owners(emailAddress), parents)"
                    ),
                    pageSize=200,
                    pageToken=page_token,
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                )
                .execute()
            )
            items.extend(resp.get("files", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return items

    def _walk_folder(
        self, folder_id: str, prefix: str, folder_prefixes: dict[str, str]
    ) -> list[SourceDocument]:
        folder_prefixes[folder_id] = prefix
        docs: list[SourceDocument] = []
        for item in self._list_folder_children(folder_id):
            mime = item.get("mimeType", "")
            name = item.get("name", "")
            if mime == GOOGLE_FOLDER_MIME:
                sub_prefix = f"{prefix}/{name}" if prefix else name
                docs.extend(self._walk_folder(item["id"], sub_prefix, folder_prefixes))
            elif not name.startswith((".", "~")) and self._is_supported_item(name, mime):
                docs.append(self._to_source_document(item, prefix))
        return sorted(docs, key=lambda d: d.path)

    def list_files(self) -> list[SourceDocument]:
        folder_prefixes: dict[str, str] = {}
        return self._walk_folder(self.folder_id, "", folder_prefixes)

    def fetch_file(self, doc: SourceDocument, dest_dir: Path | None = None) -> Path:
        if not doc.drive_file_id:
            raise ValueError(f"Missing drive_file_id for document: {doc.path}")

        target_root = Path(dest_dir) if dest_dir else self.cache_dir
        target_path = target_root / doc.path
        target_path.parent.mkdir(parents=True, exist_ok=True)

        service = self._get_service()
        if doc.mime in GOOGLE_EXPORT_MIME_MAP:
            export_mime, _ = GOOGLE_EXPORT_MIME_MAP[doc.mime]
            request = service.files().export_media(
                fileId=doc.drive_file_id,
                mimeType=export_mime,
            )
        else:
            request = service.files().get_media(
                fileId=doc.drive_file_id,
                supportsAllDrives=True,
            )

        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()

        target_path.write_bytes(buffer.getvalue())
        return target_path

    def get_changes(
        self, cursor: str | None = None
    ) -> tuple[list[SourceDocument], list[str], str | None]:
        service = self._get_service()
        if cursor is None:
            token_resp = service.changes().getStartPageToken(supportsAllDrives=True).execute()
            return self.list_files(), [], token_resp.get("startPageToken")

        folder_prefixes: dict[str, str] = {}
        self._walk_folder(self.folder_id, "", folder_prefixes)

        changed_by_id: dict[str, SourceDocument] = {}
        deleted_ids: list[str] = []
        page_token: str | None = cursor
        new_cursor: str | None = cursor

        while page_token:
            resp = (
                service.changes()
                .list(
                    pageToken=page_token,
                    fields=(
                        "nextPageToken, newStartPageToken, "
                        "changes(fileId, removed, file(id, name, mimeType, trashed, "
                        "modifiedTime, version, headRevisionId, owners(emailAddress), parents))"
                    ),
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                )
                .execute()
            )
            for change in resp.get("changes", []):
                file_id = change.get("fileId")
                file_item = change.get("file") or {}
                if change.get("removed") or file_item.get("trashed"):
                    if file_id:
                        deleted_ids.append(f"drive:{file_id}")
                    continue
                parents = file_item.get("parents") or []
                matching_parent = next((p for p in parents if p in folder_prefixes), None)
                if matching_parent is None:
                    continue
                name = file_item.get("name", "")
                mime = file_item.get("mimeType", "")
                if (
                    mime != GOOGLE_FOLDER_MIME
                    and not name.startswith((".", "~"))
                    and self._is_supported_item(name, mime)
                ):
                    doc = self._to_source_document(
                        file_item,
                        folder_prefixes[matching_parent],
                    )
                    changed_by_id[doc.source_id] = doc

            if "newStartPageToken" in resp:
                new_cursor = resp["newStartPageToken"]
            page_token = resp.get("nextPageToken")

        return sorted(changed_by_id.values(), key=lambda d: d.path), deleted_ids, new_cursor


def get_source_adapter(
    source: str | None = None,
    folder_id: str | None = None,
    owner: str = "default",
) -> SourceAdapter:
    resolved_source = (source or os.getenv("CORPUS_SOURCE", "fixture")).strip().lower()
    if resolved_source in {"drive", "gdrive"}:
        return GoogleDriveAdapter(
            folder_id=folder_id or os.getenv("GDRIVE_FOLDER_ID", DEFAULT_GDRIVE_FOLDER_ID),
            credentials_file=_resolve_credentials_file(),
            token_file=_resolve_token_file(),
            owner=owner,
        )
    if resolved_source in {"fixture", "local"}:
        return LocalFolderAdapter(root_dir=DEFAULT_LOCAL_CORPUS_DIR, owner=owner)
    raise ValueError(f"Unsupported corpus source: {resolved_source}")
