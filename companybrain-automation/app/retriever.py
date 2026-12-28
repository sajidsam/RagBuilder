from app.db import keyword_search
from app.vector_store import vector_search


def reciprocal_rank_fusion(
    vector_results: list[dict],
    keyword_results: list[dict],
    k: int = 60,
    limit: int = 10,
) -> list[dict]:
    fused_scores: dict[str, float] = {}
    items_by_id: dict[str, dict] = {}

    for rank, item in enumerate(vector_results, start=1):
        cid = item["chunk_id"]
        fused_scores[cid] = fused_scores.get(cid, 0.0) + 1.0 / (k + rank)
        if cid not in items_by_id:
            items_by_id[cid] = {
                **item,
                "vector_rank": rank,
                "keyword_rank": None,
            }
        else:
            items_by_id[cid]["vector_rank"] = rank

    for rank, item in enumerate(keyword_results, start=1):
        cid = item["chunk_id"]
        fused_scores[cid] = fused_scores.get(cid, 0.0) + 1.0 / (k + rank)
        if cid not in items_by_id:
            items_by_id[cid] = {
                **item,
                "vector_rank": None,
                "keyword_rank": rank,
            }
        else:
            items_by_id[cid]["keyword_rank"] = rank

    ranked = sorted(
        items_by_id.values(),
        key=lambda x: fused_scores[x["chunk_id"]],
        reverse=True,
    )[:limit]

    results: list[dict] = []
    for item in ranked:
        results.append({
            **item,
            "score": round(fused_scores[item["chunk_id"]], 6),
        })
    return results


def hybrid_search(
    query: str,
    limit: int = 5,
    owner: str | None = None,
    mime: str | None = None,
    folder: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    include_fixture: bool = False,
) -> dict:
    candidate_k = max(limit * 3, 15)
    vec_hits = vector_search(
        query=query,
        limit=candidate_k,
        owner=owner,
        mime=mime,
        folder=folder,
        date_from=date_from,
        date_to=date_to,
        include_fixture=include_fixture,
    )
    kw_hits = keyword_search(
        query=query,
        limit=candidate_k,
        owner=owner,
        mime=mime,
        folder=folder,
        date_from=date_from,
        date_to=date_to,
        include_fixture=include_fixture,
    )
    merged = reciprocal_rank_fusion(vec_hits, kw_hits, limit=limit)
    return {
        "query": query,
        "results": merged,
        "vector_count": len(vec_hits),
        "keyword_count": len(kw_hits),
    }
