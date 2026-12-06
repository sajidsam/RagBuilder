from pathlib import Path
from collections import defaultdict
import httpx
from langchain_text_splitters import RecursiveCharacterTextSplitter

DOCLING_URL = "http://docling:5001/v1/convert/file"
CORPUS_DIR = Path("/app/corpus")


def extract_with_docling(file_path: Path) -> dict:
    with open(file_path, "rb") as f:
        response = httpx.post(
            DOCLING_URL,
            files={"files": (file_path.name, f)},
            timeout=120.0,
        )
    response.raise_for_status()
    return response.json()


def chunk_document(docling_json: dict, source_path: str) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    pages_text = defaultdict(list)

    document = docling_json.get("document", {})
    for item in document.get("texts", []):
        text = item.get("text", "").strip()
        prov = item.get("prov", [])
        page_no = prov[0].get("page_no", 1) if prov else 1
        if text:
            pages_text[page_no].append(text)

    chunks = []
    for page_no, texts in sorted(pages_text.items()):
        full_page_text = "\n".join(texts)
        for chunk in splitter.split_text(full_page_text):
            chunks.append({
                "text": chunk,
                "page": page_no,
                "source": source_path,
            })

    return chunks


if __name__ == "__main__":
    files = [f for f in CORPUS_DIR.rglob("*.*") if f.is_file()]
    print(f"Total files found: {len(files)}")

    if files:
        first_file = files[0]
        print(f"Testing extraction on: {first_file}")
        raw_data = extract_with_docling(first_file)
        result_chunks = chunk_document(raw_data, str(first_file))
        print(f"Total chunks created: {len(result_chunks)}")
        if result_chunks:
            print("Sample chunk:", result_chunks[0])