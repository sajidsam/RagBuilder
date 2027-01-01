import hashlib
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchAny,
    MatchText,
    MatchValue,
    PayloadSchemaType,
    VectorParams,
)

from app.db import (
    get_accessible_source_ids,
    get_cached_embeddings,
    save_cached_embeddings,
)
from app.llm_client import LLMClient

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

DEFAULT_COLLECTION_NAME = "companybrain_chunks"


def get_qdrant_url() -> str:
    env_url = os.getenv("QDRANT_URL", "").strip()
    if env_url:
        return env_url
    return "http://qdrant:6333" if Path("/.dockerenv").exists() else "http://localhost:6333"


def get_collection_name() -> str:
    return (
        os.getenv("QDRANT_COLLECTION", DEFAULT_COLLECTION_NAME).strip() or DEFAULT_COLLECTION_NAME
    )


def get_qdrant_client() -> QdrantClient:
    return QdrantClient(url=get_qdrant_url(), check_compatibility=False)


def has_embedding_api_key() -> bool:
    return bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())


def qdrant_point_count() -> int:
    try:
        client = get_qdrant_client()
        name = get_collection_name()
        if not client.collection_exists(name):
            return 0
        return int(client.get_collection(name).points_count or 0)
    except Exception:
        return 0


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _point_uuid(chunk_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk_id))


class CachedGeminiEmbeddings(Embeddings):
    def __init__(self, llm_client: LLMClient | None = None, batch_size: int = 25):
        self.llm_client = llm_client or LLMClient()
        self.batch_size = batch_size
        self.model_name = self.llm_client.embedding_model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        hashes = [_content_hash(t) for t in texts]
        cached = get_cached_embeddings(list(set(hashes)), self.model_name)

        missing_texts: list[str] = []
        missing_hashes: list[str] = []
        seen_missing: set[str] = set()

        for text, h in zip(texts, hashes):
            if h not in cached and h not in seen_missing:
                seen_missing.add(h)
                missing_texts.append(text)
                missing_hashes.append(h)

        if missing_texts:
            new_vectors = self.llm_client.embed(
                missing_texts,
                batch_size=self.batch_size,
                task_type="RETRIEVAL_DOCUMENT",
            )
            to_save: list[tuple[str, str, list[float]]] = []
            for h, vec in zip(missing_hashes, new_vectors):
                cached[h] = vec
                to_save.append((h, self.model_name, vec))
            save_cached_embeddings(to_save)

        return [cached[h] for h in hashes]

    def embed_query(self, text: str) -> list[float]:
        return self.llm_client.embed_query(text, task_type="RETRIEVAL_QUERY")


def ensure_collection(
    client: QdrantClient,
    collection_name: str,
    vector_size: int,
) -> None:
    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
        for field_name, schema in [
            ("metadata.source_id", PayloadSchemaType.KEYWORD),
            ("metadata.owner", PayloadSchemaType.KEYWORD),
            ("metadata.acl", PayloadSchemaType.KEYWORD),
            ("metadata.mime", PayloadSchemaType.KEYWORD),
            ("metadata.source_type", PayloadSchemaType.KEYWORD),
            ("metadata.doc", PayloadSchemaType.TEXT),
            ("metadata.updated_at", PayloadSchemaType.DATETIME),
        ]:
            client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=schema,
            )


def _to_langchain_document(chunk: dict) -> Document:
    doc_path = chunk.get("doc") or chunk.get("source") or ""
    updated_at = chunk.get("updated_at")
    updated_iso = (
        updated_at.isoformat()
        if hasattr(updated_at, "isoformat")
        else (str(updated_at) if updated_at else "")
    )
    metadata = {
        "chunk_id": chunk["chunk_id"],
        "source_id": chunk["source_id"],
        "doc": doc_path,
        "chunk_index": chunk.get("chunk_index", 0),
        "page": chunk.get("page", 1),
        "pages": list(chunk.get("pages") or [1]),
        "headings": list(chunk.get("headings") or []),
        "mime": chunk.get("mime", ""),
        "owner": chunk.get("owner", "default"),
        "acl": list(chunk.get("acl") or ["default"]),
        "source_type": chunk.get("source_type", "fixture"),
    }
    if updated_iso:
        metadata["updated_at"] = updated_iso
    return Document(
        page_content=chunk["text"],
        metadata=metadata,
    )


def index_chunks_to_qdrant(
    chunks: list[dict],
    batch_size: int = 25,
) -> int:
    if not chunks:
        return 0

    embeddings = CachedGeminiEmbeddings(batch_size=batch_size)
    vectors = embeddings.embed_documents([ch["text"] for ch in chunks])
    vector_size = len(vectors[0])

    client = get_qdrant_client()
    collection_name = get_collection_name()
    ensure_collection(client, collection_name, vector_size)

    vector_store = QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
        distance=Distance.COSINE,
    )

    docs = [_to_langchain_document(ch) for ch in chunks]
    ids = [_point_uuid(ch["chunk_id"]) for ch in chunks]
    vector_store.add_documents(documents=docs, ids=ids)
    return len(docs)


def delete_vectors_by_source_ids(source_ids: list[str]) -> None:
    if not source_ids:
        return
    client = get_qdrant_client()
    collection_name = get_collection_name()
    if not client.collection_exists(collection_name):
        return
    client.delete(
        collection_name=collection_name,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="metadata.source_id",
                        match=MatchAny(any=source_ids),
                    )
                ]
            )
        ),
    )


def _build_qdrant_filter(
    owner: str | None = None,
    mime: str | None = None,
    folder: str | None = None,
    include_fixture: bool = False,
    allowed_source_ids: list[str] | None = None,
) -> Filter | None:
    must_conditions: list = []

    if allowed_source_ids is not None:
        must_conditions.append(
            FieldCondition(
                key="metadata.source_id",
                match=MatchAny(any=allowed_source_ids),
            )
        )
    if owner:
        should_conditions = [
            FieldCondition(key="metadata.owner", match=MatchValue(value=owner)),
            FieldCondition(key="metadata.acl", match=MatchValue(value=owner)),
        ]
        if include_fixture:
            should_conditions.append(
                FieldCondition(key="metadata.source_type", match=MatchValue(value="fixture"))
            )
        must_conditions.append(Filter(should=should_conditions))
    if mime:
        must_conditions.append(FieldCondition(key="metadata.mime", match=MatchValue(value=mime)))
    if folder:
        prefix = folder.strip("/")
        if prefix:
            must_conditions.append(FieldCondition(key="metadata.doc", match=MatchText(text=prefix)))

    if not must_conditions:
        return None
    return Filter(must=must_conditions)


def vector_search(
    query: str,
    limit: int = 10,
    owner: str | None = None,
    mime: str | None = None,
    folder: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    include_fixture: bool = False,
) -> list[dict]:
    cleaned = query.strip()
    if not cleaned:
        return []

    allowed_source_ids: list[str] | None = None
    if date_from or date_to:
        allowed_source_ids = get_accessible_source_ids(
            owner=owner,
            mime=mime,
            folder=folder,
            date_from=date_from,
            date_to=date_to,
            include_fixture=include_fixture,
        )
        if not allowed_source_ids:
            return []

    client = get_qdrant_client()
    collection_name = get_collection_name()
    if not client.collection_exists(collection_name):
        return []

    embeddings = CachedGeminiEmbeddings()
    query_vector = embeddings.embed_query(cleaned)

    vector_store = QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
        distance=Distance.COSINE,
    )

    qdrant_filter = _build_qdrant_filter(
        owner=owner,
        mime=mime,
        folder=folder,
        include_fixture=include_fixture,
        allowed_source_ids=allowed_source_ids,
    )
    fetch_k = limit * 3 if folder else limit
    pairs = vector_store.similarity_search_with_score_by_vector(
        embedding=query_vector,
        k=fetch_k,
        filter=qdrant_filter,
    )

    folder_prefix = f"{folder.strip('/')}/" if folder and folder.strip("/") else None
    results: list[dict] = []
    for doc, score in pairs:
        meta = doc.metadata or {}
        doc_path = meta.get("doc", "")
        if folder_prefix and not doc_path.startswith(folder_prefix):
            continue
        results.append(
            {
                "chunk_id": meta.get("chunk_id", ""),
                "source_id": meta.get("source_id", ""),
                "doc": doc_path,
                "page": meta.get("page", 1),
                "pages": list(meta.get("pages") or [1]),
                "headings": list(meta.get("headings") or []),
                "snippet": doc.page_content,
                "mime": meta.get("mime", ""),
                "owner": meta.get("owner", "default"),
                "source_type": meta.get("source_type", "fixture"),
                "score": float(score),
            }
        )
        if len(results) >= limit:
            break

    return results
