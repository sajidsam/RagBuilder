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

_CONTAINER_CORPUS_DIR = Path("/app/corpus")
CORPUS_DIR = (
    _CONTAINER_CORPUS_DIR
    if _CONTAINER_CORPUS_DIR.exists()
    else Path(__file__).resolve().parent.parent / "corpus"
)

_SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".xlsx", ".md", ".txt", ".html", ".csv"}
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


def list_corpus_files(corpus_dir: Path = CORPUS_DIR) -> list[Path]:
    return [
        f
        for f in sorted(corpus_dir.rglob("*"))
        if f.is_file()
        and not f.name.startswith((".", "~"))
        and f.suffix.lower() in _SUPPORTED_EXTENSIONS
    ]


def extract_with_docling(file_path: Path) -> DoclingDocument:
    result = get_converter().convert(file_path)
    return result.document


def chunk_document(document: DoclingDocument, source_path: str) -> list[dict]:
    chunker = get_chunker()
    chunks: list[dict] = []

    for chunk in chunker.chunk(dl_doc=document):
        text = chunker.contextualize(chunk=chunk).strip()
        if not text:
            continue
        pages = sorted({
            prov.page_no
            for item in chunk.meta.doc_items
            for prov in item.prov
        })
        chunks.append({
            "text": text,
            "chunk_index": len(chunks),
            "page": pages[0] if pages else 1,
            "pages": pages or [1],
            "headings": list(chunk.meta.headings or []),
            "source": source_path,
        })

    return chunks


def parse_file(file_path: Path, corpus_dir: Path = CORPUS_DIR) -> list[dict]:
    source_path = (
        file_path.relative_to(corpus_dir).as_posix()
        if file_path.is_relative_to(corpus_dir)
        else str(file_path)
    )
    doc = extract_with_docling(file_path)
    return chunk_document(doc, source_path)


def parse_corpus(corpus_dir: Path = CORPUS_DIR) -> list[dict]:
    all_chunks: list[dict] = []
    for file_path in list_corpus_files(corpus_dir):
        all_chunks.extend(parse_file(file_path, corpus_dir=corpus_dir))
    return all_chunks


if __name__ == "__main__":
    files = list_corpus_files(CORPUS_DIR)
    print(f"Total files found: {len(files)}")

    all_chunks: list[dict] = []
    empty_files: list[str] = []

    for idx, file_path in enumerate(files, start=1):
        chunks = parse_file(file_path, corpus_dir=CORPUS_DIR)
        rel_path = chunks[0]["source"] if chunks else file_path.name
        print(f"[{idx}/{len(files)}] {rel_path} -> {len(chunks)} chunks", flush=True)
        if not chunks:
            empty_files.append(str(file_path))
        all_chunks.extend(chunks)

    print(f"Total chunks created across all files: {len(all_chunks)}")
    if empty_files:
        print("Files with 0 chunks:", empty_files)
    if all_chunks:
        print("Sample chunk:", all_chunks[0])