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
            "page": pages[0] if pages else 1,
            "pages": pages or [1],
            "headings": list(chunk.meta.headings or []),
            "source": source_path,
        })

    return chunks


if __name__ == "__main__":
    files = [f for f in sorted(CORPUS_DIR.rglob("*")) if f.is_file()]
    print(f"Total files found: {len(files)}")

    if files:
        first_file = files[0]
        print(f"Testing extraction on: {first_file}")
        doc = extract_with_docling(first_file)
        result_chunks = chunk_document(doc, str(first_file))
        print(f"Total chunks created: {len(result_chunks)}")
        if result_chunks:
            print("Sample chunk:", result_chunks[0])