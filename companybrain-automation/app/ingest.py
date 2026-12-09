import argparse
import hashlib
import mimetypes
from pathlib import Path
import tempfile

from app.db import (
    delete_documents,
    get_document_by_checksum,
    get_existing_checksums,
    get_sync_cursor,
    init_db,
    save_sync_cursor,
    upsert_document_and_chunks,
)
from app.parser import chunk_document, extract_with_docling, parse_source
from app.source_adapter import SourceDocument, get_source_adapter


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

    for doc_info in docs:
        doc_chunks = chunks_by_source.get(doc_info["source_id"], [])
        upsert_document_and_chunks(doc_info, doc_chunks)

    deleted_count = delete_documents(result["deleted_source_ids"])
    if adapter.source_type == "drive" and result["next_cursor"]:
        save_sync_cursor(key, result["next_cursor"])

    return {
        "source_type": adapter.source_type,
        "indexed_documents": len(docs),
        "skipped_documents": len(result["skipped_files"]),
        "deleted_documents": deleted_count,
        "chunks_written": len(chunks),
        "next_cursor": result["next_cursor"],
    }


def ingest_uploaded_file(
    filename: str,
    content: bytes,
    content_type: str = "",
    owner: str = "default",
) -> dict:
    init_db()
    clean_name = Path(filename).name
    checksum = hashlib.sha256(content).hexdigest()

    existing = get_document_by_checksum(checksum)
    if existing:
        return {
            "status": "skipped_duplicate",
            "document": existing,
            "chunks_written": 0,
        }

    mime = content_type or mimetypes.guess_type(clean_name)[0] or "application/octet-stream"
    source_id = f"upload:{checksum[:16]}:{clean_name}"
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

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir) / clean_name
        tmp_path.write_bytes(content)
        doc = extract_with_docling(tmp_path)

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
    upsert_document_and_chunks(doc_info, chunks)

    return {
        "status": "indexed",
        "document": doc_info,
        "chunks_written": len(chunks),
    }


def _parse_args() -> argparse.Namespace:
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", choices=["fixture", "local", "drive", "gdrive"], default=None)
    cli.add_argument("--folder-id", default=None)
    cli.add_argument("--owner", default="default")
    cli.add_argument("--full", action="store_true")
    return cli.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    summary = ingest_from_source(
        source=args.source,
        folder_id=args.folder_id,
        owner=args.owner,
        use_saved_cursor=not args.full,
    )
    print(summary)
