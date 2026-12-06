from pathlib import Path
from docling.document_converter import DocumentConverter
from docling_core.types.doc import DoclingDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter

_CONTAINER_CORPUS_DIR = Path("/app/corpus")
CORPUS_DIR = (
    _CONTAINER_CORPUS_DIR
    if _CONTAINER_CORPUS_DIR.exists()
    else Path(__file__).resolve().parent.parent / "corpus"
)

_converter: DocumentConverter | None = None


def get_converter() -> DocumentConverter:
    global _converter
    if _converter is None:
        _converter = DocumentConverter()
    return _converter


def extract_with_docling(file_path: Path) -> DoclingDocument:
    result = get_converter().convert(file_path)
    return result.document


def _extract_pages_markdown(document: DoclingDocument) -> dict[int, str]:
    pages_markdown: dict[int, str] = {}

    if document.pages:
        for page_no in sorted(document.pages.keys()):
            page_text = document.export_to_markdown(page_no=page_no).strip()
            if page_text:
                pages_markdown[page_no] = page_text
        return pages_markdown

    full_text = document.export_to_markdown().strip()
    if full_text:
        pages_markdown[1] = full_text
    return pages_markdown


def chunk_document(document: DoclingDocument, source_path: str) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks: list[dict] = []

    for page_no, page_text in _extract_pages_markdown(document).items():
        for chunk in splitter.split_text(page_text):
            chunks.append({
                "text": chunk,
                "page": page_no,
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