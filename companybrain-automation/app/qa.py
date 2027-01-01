import json
import re
import time
import uuid
from pathlib import Path

from app.db import insert_query_log
from app.llm_client import LLMClient
from app.mcp_client import extract_urls, fetch_urls_via_mcp, is_mcp_enabled
from app.retriever import hybrid_search

SYSTEM_PROMPT = (
    "You are Company Brain, an internal company assistant. "
    "Answer the user's question using ONLY the numbered context chunks provided below. "
    "Do not use outside knowledge, assumptions, or unstated facts. "
    "If the provided context does not contain enough information to answer the question, "
    'you MUST refuse by setting "refused" to true, setting "cited_sources" to [], '
    'and setting "answer" to "I do not know based on the available company documents.". '
    "When answering, cite source numbers inline like [1], [2] and list all used source numbers "
    'in "cited_sources". '
    "Respond strictly as valid JSON with keys: "
    '"answer" (string), "cited_sources" (array of integers), "refused" (boolean).'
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
                refused = bool(data.get("refused", False)) or _is_refusal_text(data["answer"])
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


def _emit_query_log(log_entry: dict) -> None:
    print(json.dumps(log_entry), flush=True)
    db_entry = {
        "trace_id": log_entry["trace_id"],
        "question": log_entry["question"],
        "owner": log_entry.get("owner") or "default",
        "latency_ms": float(log_entry["latency_ms"]),
        "token_count": int(log_entry.get("token_count") or 0),
        "model": str(log_entry.get("model") or ""),
        "provider": str(log_entry.get("provider") or ""),
        "retrieved_chunk_ids": list(log_entry.get("retrieved_chunk_ids") or []),
        "citation_count": int(log_entry.get("citation_count") or 0),
        "missing_citation": bool(
            (not log_entry.get("refused")) and int(log_entry.get("citation_count") or 0) == 0
        ),
        "refused": bool(log_entry.get("refused")),
        "rate_limit_hits": int(log_entry.get("rate_limit_hits") or 0),
        "error_code": log_entry.get("error_code"),
    }
    try:
        insert_query_log(db_entry)
    except Exception as exc:
        print(
            json.dumps(
                {"event": "query_log_error", "trace_id": log_entry["trace_id"], "error": str(exc)}
            ),
            flush=True,
        )


def _extract_error_code(exc: Exception) -> str:
    text = str(exc)
    if "429" in text or "rate limit" in text.lower() or "resource_exhausted" in text.lower():
        return "429"
    response = getattr(exc, "response", None)
    status_code = getattr(response, "status_code", None)
    if status_code:
        return str(status_code)
    return type(exc).__name__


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

    trace_id = uuid.uuid4().hex[:16]
    started = time.perf_counter()
    chunks: list[dict] = []
    mcp_tool_calls: list[dict] = []
    mcp_server_name: str | None = None
    llm: LLMClient | None = None

    try:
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
                "trace_id": trace_id,
                "question": cleaned_q,
                "owner": owner or "default",
                "latency_ms": latency_ms,
                "token_count": 0,
                "provider": "none",
                "model": "none",
                "retrieved_chunk_ids": [],
                "citation_count": 0,
                "rejected_citations": 0,
                "mcp_tool_calls": mcp_tool_calls,
                "rate_limit_hits": 0,
                "error_code": None,
                "refused": True,
            }
            _emit_query_log(log_entry)
            return {
                "trace_id": trace_id,
                "question": cleaned_q,
                "answer": answer_text,
                "refused": True,
                "citations": [],
                "retrieved_count": 0,
                "rejected_citations": 0,
                "meta": {
                    "trace_id": trace_id,
                    "retrieval": "dense + keyword",
                    "fusion": "RRF",
                    "vector_count": search_res.get("vector_count", 0),
                    "keyword_count": search_res.get("keyword_count", 0),
                    "chunks_retrieved": 0,
                    "chunks_cited": 0,
                    "token_count": 0,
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
            "trace_id": trace_id,
            "question": cleaned_q,
            "owner": owner or "default",
            "latency_ms": latency_ms,
            "token_count": llm.last_token_count,
            "provider": llm.last_provider,
            "model": llm.last_model,
            "retrieved_chunk_ids": [ch["chunk_id"] for ch in chunks],
            "citation_count": len(citations),
            "rejected_citations": rejected_count,
            "mcp_tool_calls": mcp_tool_calls,
            "rate_limit_hits": llm.last_rate_limit_hits,
            "error_code": None,
            "refused": refused,
        }
        _emit_query_log(log_entry)

        return {
            "trace_id": trace_id,
            "question": cleaned_q,
            "answer": answer_text,
            "refused": refused,
            "citations": citations,
            "retrieved_count": len(chunks),
            "rejected_citations": rejected_count,
            "meta": {
                "trace_id": trace_id,
                "retrieval": "dense + keyword",
                "fusion": "RRF",
                "vector_count": search_res.get("vector_count", 0),
                "keyword_count": search_res.get("keyword_count", 0),
                "chunks_retrieved": len(chunks),
                "chunks_cited": len(citations),
                "token_count": llm.last_token_count,
                "provider": llm.last_provider,
                "model": llm.last_model,
                "latency_ms": latency_ms,
                "owner_filter": owner or "all",
                "mcp_server": mcp_server_name,
                "mcp_calls": len(mcp_tool_calls),
            },
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        error_code = _extract_error_code(exc)
        _emit_query_log(
            {
                "event": "ask",
                "trace_id": trace_id,
                "question": cleaned_q,
                "owner": owner or "default",
                "latency_ms": latency_ms,
                "token_count": llm.last_token_count if llm else 0,
                "provider": llm.last_provider if llm else "",
                "model": llm.last_model if llm else "",
                "retrieved_chunk_ids": [ch["chunk_id"] for ch in chunks],
                "citation_count": 0,
                "rejected_citations": 0,
                "mcp_tool_calls": mcp_tool_calls,
                "rate_limit_hits": (
                    llm.last_rate_limit_hits if llm else (1 if error_code == "429" else 0)
                ),
                "error_code": error_code,
                "refused": False,
            }
        )
        raise
