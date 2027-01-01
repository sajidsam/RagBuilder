import argparse
import hashlib
from pathlib import Path

from docling.chunking import HybridChunker
from docling.document_converter import DocumentConverter
from docling_core.transforms.chunker.hierarchical_chunker import (
    ChunkingDocSerializer,
    ChunkingSerializerProvider,
)
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from docling_core.transforms.serializer.markdown import MarkdownTableSerializer
from docling_core.types.doc import DoclingDocument

from app.source_adapter import (
    DEFAULT_LOCAL_CORPUS_DIR,
    SUPPORTED_EXTENSIONS,
    LocalFolderAdapter,
    SourceAdapter,
    SourceDocument,
    get_source_adapter,
)

CORPUS_DIR = DEFAULT_LOCAL_CORPUS_DIR

_TOKENIZER_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
_MAX_CHUNK_TOKENS = 512

_converter: DocumentConverter | None = None
_chunker: HybridChunker | None = None


class _MarkdownTableSerializerProvider(ChunkingSerializerProvider):
    def get_serializer(self, doc: DoclingDocument) -> ChunkingDocSerializer:
        return ChunkingDocSerializer(
            doc=doc,
            table_serializer=MarkdownTableSerializer(),
        )


def get_converter() -> DocumentConverter:
    global _converter
    if _converter is None:
        _converter = DocumentConverter()
    return _converter


def get_chunker() -> HybridChunker:
    global _chunker
    if _chunker is None:
        tokenizer = HuggingFaceTokenizer.from_pretrained(
            model_name=_TOKENIZER_MODEL,
            max_tokens=_MAX_CHUNK_TOKENS,
        )
        _chunker = HybridChunker(
            tokenizer=tokenizer,
            serializer_provider=_MarkdownTableSerializerProvider(),
            merge_peers=True,
        )
    return _chunker


def compute_checksum(file_path: Path) -> str:
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def build_chunk_id(source_type: str, source_path: str, checksum: str, chunk_index: int) -> str:
    raw = f"{source_type}:{source_path}:{checksum}:{chunk_index}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def list_corpus_files(corpus_dir: Path = CORPUS_DIR) -> list[Path]:
    return [
        f
        for f in sorted(corpus_dir.rglob("*"))
        if f.is_file()
        and not f.name.startswith((".", "~"))
        and f.suffix.lower() in SUPPORTED_EXTENSIONS
    ]


def extract_with_docling(file_path: Path) -> DoclingDocument:
    result = get_converter().convert(file_path)
    return result.document


def chunk_document(
    document: DoclingDocument,
    source_path: str,
    doc_meta: SourceDocument | None = None,
    checksum: str = "",
) -> list[dict]:
    chunker = get_chunker()
    chunks: list[dict] = []
    source_type = doc_meta.source_type if doc_meta else "fixture"

    for chunk in chunker.chunk(dl_doc=document):
        text = chunker.contextualize(chunk=chunk).strip()
        if not text:
            continue
        chunk_index = len(chunks)
        pages = sorted({prov.page_no for item in chunk.meta.doc_items for prov in item.prov})
        chunks.append(
            {
                "chunk_id": build_chunk_id(source_type, source_path, checksum, chunk_index),
                "text": text,
                "chunk_index": chunk_index,
                "page": pages[0] if pages else 1,
                "pages": pages or [1],
                "headings": list(chunk.meta.headings or []),
                "source": source_path,
                "source_type": source_type,
                "source_id": doc_meta.source_id if doc_meta else f"fixture:{source_path}",
                "drive_file_id": doc_meta.drive_file_id if doc_meta else None,
                "revision": doc_meta.revision if doc_meta else "",
                "mime": doc_meta.mime if doc_meta else "",
                "owner": doc_meta.owner if doc_meta else "fixture",
                "acl": list(doc_meta.acl) if doc_meta else ["fixture"],
                "checksum": checksum,
            }
        )

    return chunks


def parse_file(
    file_path: Path,
    corpus_dir: Path = CORPUS_DIR,
    doc_meta: SourceDocument | None = None,
) -> list[dict]:
    source_path = (
        doc_meta.path
        if doc_meta
        else (
            file_path.relative_to(corpus_dir).as_posix()
            if file_path.is_relative_to(corpus_dir)
            else str(file_path)
        )
    )
    checksum = compute_checksum(file_path)
    doc = extract_with_docling(file_path)
    return chunk_document(doc, source_path, doc_meta=doc_meta, checksum=checksum)


def parse_corpus(corpus_dir: Path = CORPUS_DIR) -> list[dict]:
    adapter = LocalFolderAdapter(root_dir=corpus_dir)
    return parse_source(adapter)["chunks"]


def parse_source(
    adapter: SourceAdapter,
    cache_dir: Path | None = None,
    cursor: str | None = None,
    existing_checksums: dict[str, str] | None = None,
) -> dict:
    docs, deleted_ids, next_cursor = adapter.get_changes(cursor=cursor)
    all_chunks: list[dict] = []
    parsed_docs: list[dict] = []
    skipped_files: list[str] = []
    known = existing_checksums or {}

    for doc_meta in docs:
        local_path = adapter.fetch_file(doc_meta, dest_dir=cache_dir)
        checksum = compute_checksum(local_path)
        if known.get(doc_meta.source_id) == checksum:
            skipped_files.append(doc_meta.path)
            continue
        chunks = parse_file(local_path, doc_meta=doc_meta)
        pages = sorted({p for ch in chunks for p in ch["pages"]})
        parsed_docs.append(
            {
                "source_id": doc_meta.source_id,
                "drive_file_id": doc_meta.drive_file_id,
                "source_type": doc_meta.source_type,
                "path": doc_meta.path,
                "mime": doc_meta.mime,
                "owner": doc_meta.owner,
                "acl": list(doc_meta.acl),
                "revision": doc_meta.revision,
                "pages": pages,
                "checksum": checksum,
                "chunk_count": len(chunks),
            }
        )
        all_chunks.extend(chunks)

    return {
        "documents": parsed_docs,
        "chunks": all_chunks,
        "deleted_source_ids": deleted_ids,
        "skipped_files": skipped_files,
        "next_cursor": next_cursor,
    }


def _parse_args() -> argparse.Namespace:
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", choices=["fixture", "local", "drive", "gdrive"], default=None)
    cli.add_argument("--folder-id", default=None)
    cli.add_argument("--cursor", default=None)
    cli.add_argument("--owner", default="default")
    return cli.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    adapter = get_source_adapter(
        source=args.source,
        folder_id=args.folder_id,
        owner=args.owner,
    )
    print(f"Source mode: {adapter.source_type}")

    result = parse_source(adapter, cursor=args.cursor)
    docs = result["documents"]
    all_chunks = result["chunks"]

    print(f"Total files processed: {len(docs)}")
    for idx, doc_info in enumerate(docs, start=1):
        print(f"[{idx}/{len(docs)}] {doc_info['path']} -> {doc_info['chunk_count']} chunks")

    print(f"Total chunks created: {len(all_chunks)}")
    print(f"Next sync cursor: {result['next_cursor']}")
    if all_chunks:
        print("Sample chunk:", all_chunks[0])
