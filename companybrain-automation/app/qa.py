import json
from pathlib import Path
import re
import time

from app.llm_client import LLMClient
from app.mcp_client import extract_urls, fetch_urls_via_mcp, is_mcp_enabled
from app.retriever import hybrid_search

SYSTEM_PROMPT = (
    "You are Company Brain, an internal company assistant. "
    "Answer the user's question using ONLY the numbered context chunks provided below. "
    "Do not use outside knowledge, assumptions, or unstated facts. "
    "If the provided context does not contain enough information to answer the question, "
    "you MUST refuse by setting \"refused\" to true, setting \"cited_sources\" to [], "
    "and setting \"answer\" to \"I do not know based on the available company documents.\". "
    "When answering, cite source numbers inline like [1], [2] and list all used source numbers "
    "in \"cited_sources\". "
    "Respond strictly as valid JSON with keys: "
    "\"answer\" (string), \"cited_sources\" (array of integers), \"refused\" (boolean)."
)

_CITE_PATTERN = re.compile(r"\[(\d+)\]")


def _format_context(chunks: list[dict]) -> str:
    blocks: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        headings = " > ".join(chunk.get("headings") or []) or "-"
        header = (
            f"[{idx}] doc_id={chunk['source_id']} | file={chunk['doc']} "
            f"| page={chunk['page']} | headings={headings}"
        )
        blocks.append(f"{header}\n{chunk['snippet']}")
    return "\n\n---\n\n".join(blocks)


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _is_refusal_text(text: str) -> bool:
    lowered = text.strip().lower()
    prefixes = (
        "i do not know",
        "i don't know",
        "no access",
        "cannot answer",
        "insufficient information",
    )
    return lowered.startswith(prefixes)


def _parse_llm_payload(raw_text: str) -> dict:
    cleaned = _strip_json_fences(raw_text)
    candidates = [cleaned]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        candidates.append(cleaned[start : end + 1])

    for candidate in candidates:
        try:
            data = json.loads(candidate)
            if isinstance(data, dict) and isinstance(data.get("answer"), str):
                raw_cited = data.get("cited_sources") or []
                cited_nums: list[int] = []
                if isinstance(raw_cited, list):
                    for item in raw_cited:
                        try:
                            cited_nums.append(int(item))
                        except (TypeError, ValueError):
                            continue
                refused = bool(data.get("refused", False)) or _is_refusal_text(
                    data["answer"]
                )
                return {
                    "answer": data["answer"].strip(),
                    "cited_sources": cited_nums,
                    "refused": refused,
                }
        except json.JSONDecodeError:
            continue

    inline_nums = [int(m) for m in _CITE_PATTERN.findall(cleaned)]
    return {
        "answer": cleaned,
        "cited_sources": inline_nums,
        "refused": _is_refusal_text(cleaned),
    }


def _verify_and_remap_citations(
    answer_text: str,
    cited_sources: list[int],
    by_index: dict[int, dict],
    refused: bool,
) -> tuple[str, list[dict], bool, int]:
    if refused or _is_refusal_text(answer_text):
        cleaned_answer = _CITE_PATTERN.sub("", answer_text).strip()
        if not cleaned_answer:
            cleaned_answer = "I do not know based on the available company documents."
        return cleaned_answer, [], True, 0

    inline_nums = [int(m) for m in _CITE_PATTERN.findall(answer_text)]
    combined_raw: list[int] = []
    for num in cited_sources + inline_nums:
        if num not in combined_raw:
            combined_raw.append(num)

    valid_nums: list[int] = []
    rejected_count = 0
    for num in combined_raw:
        if num in by_index:
            valid_nums.append(num)
        else:
            rejected_count += 1

    if not valid_nums:
        return (
            "I do not know based on the available company documents.",
            [],
            True,
            rejected_count,
        )

    remap = {orig_num: new_num for new_num, orig_num in enumerate(valid_nums, start=1)}

    rewritten_answer = re.sub(
        r"\s*\[(\d+)\]",
        lambda m: f" [{remap[int(m.group(1))]}]" if int(m.group(1)) in remap else "",
        answer_text,
    )
    rewritten_answer = re.sub(r" {2,}", " ", rewritten_answer).strip()

    citations: list[dict] = []
    for orig_num in valid_nums:
        chunk = by_index[orig_num]
        doc_path = chunk.get("doc", "")
        source_type = chunk.get("source_type", "fixture")
        if chunk.get("title"):
            title = chunk["title"]
        elif doc_path:
            title = Path(doc_path).stem.replace("_", " ")
        else:
            title = chunk["source_id"]
        citation_item = {
            "num": remap[orig_num],
            "doc_id": chunk["source_id"],
            "doc": doc_path,
            "title": title,
            "page": chunk["page"],
            "pages": list(chunk.get("pages") or [chunk["page"]]),
            "headings": list(chunk.get("headings") or []),
            "snippet": chunk["snippet"],
            "chunk_id": chunk["chunk_id"],
            "source_type": source_type,
            "mime": chunk.get("mime", ""),
            "owner": chunk.get("owner", "default"),
            "score": chunk.get("score"),
            "verified": True,
        }
        if chunk.get("url"):
            citation_item["url"] = chunk["url"]
        citations.append(citation_item)

    return rewritten_answer, citations, False, rejected_count


def answer_question(
    question: str,
    limit: int = 5,
    owner: str | None = None,
    mime: str | None = None,
    folder: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    include_fixture: bool = False,
) -> dict:
    cleaned_q = question.strip()
    if not cleaned_q:
        raise ValueError("Question cannot be empty.")

    started = time.perf_counter()
    search_res = hybrid_search(
        query=cleaned_q,
        limit=limit,
        owner=owner,
        mime=mime,
        folder=folder,
        date_from=date_from,
        date_to=date_to,
        include_fixture=include_fixture,
    )
    chunks = list(search_res.get("results") or [])
    mcp_tool_calls: list[dict] = []
    mcp_server_name: str | None = None

    urls = extract_urls(cleaned_q) if is_mcp_enabled() else []
    if urls:
        mcp_res = fetch_urls_via_mcp(urls)
        mcp_server_name = mcp_res.get("server_name")
        mcp_tool_calls = mcp_res.get("tool_calls") or []
        mcp_chunks = mcp_res.get("chunks") or []
        if mcp_chunks:
            chunks = mcp_chunks + chunks

    if not chunks:
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        answer_text = (
            "No access or no matching passages were found for this user."
            if owner
            else "I do not know. No matching passages were found in the indexed documents."
        )
        log_entry = {
            "event": "ask",
            "question": cleaned_q,
            "latency_ms": latency_ms,
            "retrieved_chunk_ids": [],
            "citation_count": 0,
            "mcp_tool_calls": mcp_tool_calls,
            "refused": True,
        }
        print(json.dumps(log_entry), flush=True)
        return {
            "question": cleaned_q,
            "answer": answer_text,
            "refused": True,
            "citations": [],
            "retrieved_count": 0,
            "rejected_citations": 0,
            "meta": {
                "retrieval": "dense + keyword",
                "fusion": "RRF",
                "vector_count": search_res.get("vector_count", 0),
                "keyword_count": search_res.get("keyword_count", 0),
                "chunks_retrieved": 0,
                "chunks_cited": 0,
                "provider": "none",
                "model": "none",
                "latency_ms": latency_ms,
                "owner_filter": owner or "all",
                "mcp_server": mcp_server_name,
                "mcp_calls": len(mcp_tool_calls),
            },
        }

    by_index = {idx: chunk for idx, chunk in enumerate(chunks, start=1)}
    context_text = _format_context(chunks)
    prompt = f"Question: {cleaned_q}\n\nContext chunks:\n{context_text}"

    llm = LLMClient()
    raw_reply = llm.chat(prompt=prompt, system_prompt=SYSTEM_PROMPT)
    parsed = _parse_llm_payload(raw_reply)

    answer_text, citations, refused, rejected_count = _verify_and_remap_citations(
        answer_text=parsed["answer"],
        cited_sources=parsed["cited_sources"],
        by_index=by_index,
        refused=parsed["refused"],
    )

    latency_ms = round((time.perf_counter() - started) * 1000, 1)
    log_entry = {
        "event": "ask",
        "question": cleaned_q,
        "latency_ms": latency_ms,
        "provider": llm.last_provider,
        "model": llm.last_model,
        "retrieved_chunk_ids": [ch["chunk_id"] for ch in chunks],
        "citation_count": len(citations),
        "rejected_citations": rejected_count,
        "mcp_tool_calls": mcp_tool_calls,
        "refused": refused,
    }
    print(json.dumps(log_entry), flush=True)

    return {
        "question": cleaned_q,
        "answer": answer_text,
        "refused": refused,
        "citations": citations,
        "retrieved_count": len(chunks),
        "rejected_citations": rejected_count,
        "meta": {
            "retrieval": "dense + keyword",
            "fusion": "RRF",
            "vector_count": search_res.get("vector_count", 0),
            "keyword_count": search_res.get("keyword_count", 0),
            "chunks_retrieved": len(chunks),
            "chunks_cited": len(citations),
            "provider": llm.last_provider,
            "model": llm.last_model,
            "latency_ms": latency_ms,
            "owner_filter": owner or "all",
            "mcp_server": mcp_server_name,
            "mcp_calls": len(mcp_tool_calls),
        },
    }
