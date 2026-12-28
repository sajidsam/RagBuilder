import argparse
import hashlib
import mimetypes
import os
from pathlib import Path
import threading

from app.db import (
    count_documents,
    delete_documents,
    get_all_chunks_for_indexing,
    get_document_by_checksum,
    get_existing_checksums,
    get_sync_cursor,
    init_db,
    save_sync_cursor,
    upsert_document_and_chunks,
)
from app.parser import chunk_document, extract_with_docling, parse_source
from app.source_adapter import SourceDocument, get_source_adapter
from app.vector_store import (
    delete_vectors_by_source_ids,
    has_embedding_api_key,
    index_chunks_to_qdrant,
    qdrant_point_count,
)

DEFAULT_UPLOADS_DIR = (
    Path("/app/uploads")
    if Path("/app").exists()
    else Path(__file__).resolve().parent.parent / "uploads"
)

_seed_lock = threading.Lock()
_seed_state: dict = {
    "state": "idle",
    "detail": None,
}


def _sync_key(source_type: str, folder_id: str | None) -> str:
    if source_type == "drive":
        return f"drive:{folder_id or 'default'}"
    return "fixture:local"


def ingest_from_source(
    source: str | None = None,
    folder_id: str | None = None,
    owner: str = "default",
    use_saved_cursor: bool = True,
) -> dict:
    init_db()
    adapter = get_source_adapter(source=source, folder_id=folder_id, owner=owner)
    key = _sync_key(adapter.source_type, getattr(adapter, "folder_id", None))

    cursor = (
        get_sync_cursor(key)
        if use_saved_cursor and adapter.source_type == "drive"
        else None
    )
    existing = get_existing_checksums(source_type=adapter.source_type)

    result = parse_source(
        adapter,
        cursor=cursor,
        existing_checksums=existing,
    )

    docs = result["documents"]
    chunks = result["chunks"]
    chunks_by_source: dict[str, list[dict]] = {}
    for ch in chunks:
        chunks_by_source.setdefault(ch["source_id"], []).append(ch)

    embed_enabled = has_embedding_api_key()
    vectors_written = 0
    for doc_info in docs:
        source_id = doc_info["source_id"]
        doc_chunks = chunks_by_source.get(source_id, [])
        if source_id in existing:
            delete_vectors_by_source_ids([source_id])
        if doc_chunks and embed_enabled:
            vectors_written += index_chunks_to_qdrant(doc_chunks)
        upsert_document_and_chunks(doc_info, doc_chunks)

    deleted_ids = result["deleted_source_ids"]
    deleted_count = delete_documents(deleted_ids)
    delete_vectors_by_source_ids(deleted_ids)

    if adapter.source_type == "drive" and result["next_cursor"]:
        save_sync_cursor(key, result["next_cursor"])

    return {
        "source_type": adapter.source_type,
        "indexed_documents": len(docs),
        "skipped_documents": len(result["skipped_files"]),
        "deleted_documents": deleted_count,
        "chunks_written": len(chunks),
        "vectors_written": vectors_written,
        "vectors_skipped_no_api_key": not embed_enabled,
        "next_cursor": result["next_cursor"],
    }


def index_existing_chunks_to_qdrant() -> dict:
    init_db()
    if not has_embedding_api_key():
        return {
            "chunks_found": 0,
            "vectors_written": 0,
            "vectors_skipped_no_api_key": True,
        }
    chunks = get_all_chunks_for_indexing()
    vectors_written = index_chunks_to_qdrant(chunks)
    return {
        "chunks_found": len(chunks),
        "vectors_written": vectors_written,
        "vectors_skipped_no_api_key": False,
    }


def seed_if_empty(source: str = "fixture") -> dict:
    init_db()
    doc_count = count_documents()
    if doc_count > 0:
        if has_embedding_api_key() and qdrant_point_count() == 0:
            vec_res = index_existing_chunks_to_qdrant()
            return {"status": "backfilled_vectors", "documents": doc_count, **vec_res}
        return {"status": "already_seeded", "documents": doc_count}

    res = ingest_from_source(source=source, use_saved_cursor=False)
    return {"status": "seeded", **res}


def get_seed_status() -> dict:
    with _seed_lock:
        return dict(_seed_state)


def _run_background_seed() -> None:
    try:
        summary = seed_if_empty(source="fixture")
        with _seed_lock:
            _seed_state["state"] = "done"
            _seed_state["detail"] = summary
    except Exception as exc:
        with _seed_lock:
            _seed_state["state"] = "error"
            _seed_state["detail"] = str(exc)


def start_background_seed() -> None:
    if os.getenv("AUTO_SEED", "true").strip().lower() in {"0", "false", "no"}:
        return
    needs_docs = count_documents() == 0
    needs_vectors = has_embedding_api_key() and qdrant_point_count() == 0
    if not needs_docs and not needs_vectors:
        with _seed_lock:
            _seed_state["state"] = "done"
            _seed_state["detail"] = {"status": "already_seeded"}
        return

    with _seed_lock:
        if _seed_state["state"] == "running":
            return
        _seed_state["state"] = "running"
        _seed_state["detail"] = None

    thread = threading.Thread(target=_run_background_seed, daemon=True)
    thread.start()


def get_upload_file_path(owner: str, checksum: str, filename: str) -> Path:
    clean_name = Path(filename).name
    owner_tag = hashlib.sha256(owner.encode("utf-8")).hexdigest()[:8]
    return DEFAULT_UPLOADS_DIR / owner_tag / f"{checksum[:16]}_{clean_name}"


def ingest_uploaded_file(
    filename: str,
    content: bytes,
    content_type: str = "",
    owner: str = "default",
) -> dict:
    init_db()
    clean_name = Path(filename).name
    checksum = hashlib.sha256(content).hexdigest()

    existing = get_document_by_checksum(checksum, owner=owner)
    if existing:
        return {
            "status": "skipped_duplicate",
            "document": existing,
            "chunks_written": 0,
            "vectors_written": 0,
        }

    mime = content_type or mimetypes.guess_type(clean_name)[0] or "application/octet-stream"
    owner_tag = hashlib.sha256(owner.encode("utf-8")).hexdigest()[:8]
    source_id = f"upload:{owner_tag}:{checksum[:16]}:{clean_name}"
    doc_meta = SourceDocument(
        source_id=source_id,
        drive_file_id=None,
        source_type="fixture",
        path=f"uploads/{clean_name}",
        mime=mime,
        owner=owner,
        acl=[owner],
        revision=checksum[:12],
        modified_time="",
    )

    saved_path = get_upload_file_path(owner=owner, checksum=checksum, filename=clean_name)
    saved_path.parent.mkdir(parents=True, exist_ok=True)
    saved_path.write_bytes(content)
    doc = extract_with_docling(saved_path)

    chunks = chunk_document(doc, doc_meta.path, doc_meta=doc_meta, checksum=checksum)
    for ch in chunks:
        ch["source_type"] = "upload"

    doc_info = {
        "source_id": source_id,
        "drive_file_id": None,
        "source_type": "upload",
        "revision": checksum[:12],
        "path": doc_meta.path,
        "mime": mime,
        "owner": owner,
        "acl": [owner],
        "pages": sorted({p for ch in chunks for p in ch["pages"]}),
        "checksum": checksum,
    }
    vectors_written = (
        index_chunks_to_qdrant(chunks) if has_embedding_api_key() and chunks else 0
    )
    upsert_document_and_chunks(doc_info, chunks)

    return {
        "status": "indexed",
        "document": doc_info,
        "chunks_written": len(chunks),
        "vectors_written": vectors_written,
    }


def _parse_args() -> argparse.Namespace:
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", choices=["fixture", "local", "drive", "gdrive"], default=None)
    cli.add_argument("--folder-id", default=None)
    cli.add_argument("--owner", default="default")
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--vectors-only", action="store_true")
    cli.add_argument("--seed", action="store_true")
    return cli.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    if args.seed:
        summary = seed_if_empty(source=args.source or "fixture")
    elif args.vectors_only:
        summary = index_existing_chunks_to_qdrant()
    else:
        summary = ingest_from_source(
            source=args.source,
            folder_id=args.folder_id,
            owner=args.owner,
            use_saved_cursor=not args.full,
        )
    print(summary)
