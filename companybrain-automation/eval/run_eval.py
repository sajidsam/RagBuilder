import argparse
import csv
from pathlib import Path
import statistics
import sys
import time

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.qa import answer_question
from app.retriever import hybrid_search

DEFAULT_CSV = Path(__file__).resolve().parent / "questions.csv"


def load_questions(csv_path: Path, limit: int | None = None) -> list[dict]:
    rows: list[dict] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            question = (row.get("question") or "").strip()
            if not question:
                continue
            expected_docs = [
                item.strip().lower()
                for item in (row.get("expected_doc_ids") or "").split(";")
                if item.strip()
            ]
            expected_keywords = [
                item.strip().lower()
                for item in (row.get("expected_answer_keywords") or "").split(";")
                if item.strip()
            ]
            should_refuse = (row.get("should_refuse") or "n").strip().lower() == "y"
            rows.append({
                "question": question,
                "expected_doc_ids": expected_docs,
                "expected_keywords": expected_keywords,
                "should_refuse": should_refuse,
            })
            if limit and len(rows) >= limit:
                break
    return rows


def _doc_matches(item: dict, expected_ids: list[str]) -> bool:
    haystack = " ".join([
        str(item.get("source_id") or ""),
        str(item.get("doc_id") or ""),
        str(item.get("doc") or ""),
        str(item.get("title") or ""),
    ]).lower()
    return any(exp in haystack for exp in expected_ids)


def _citation_has_keywords(citations: list[dict], expected_keywords: list[str]) -> bool:
    if not expected_keywords:
        return True
    combined = " ".join(str(c.get("snippet") or "") for c in citations).lower()
    needed = min(2, len(expected_keywords))
    hits = sum(1 for kw in expected_keywords if kw in combined)
    return hits >= needed


def run_eval(
    csv_path: Path,
    k: int = 5,
    owner: str | None = None,
    include_fixture: bool = True,
    retrieval_only: bool = False,
    limit: int | None = None,
) -> dict:
    questions = load_questions(csv_path, limit=limit)
    results: list[dict] = []
    latencies_ms: list[float] = []

    answerable_total = 0
    hit_at_k_count = 0
    citation_ok_count = 0
    refusal_ok_count = 0

    for idx, row in enumerate(questions, start=1):
        started = time.perf_counter()
        if retrieval_only:
            res = hybrid_search(
                query=row["question"],
                limit=k,
                owner=owner,
                include_fixture=include_fixture,
            )
            retrieved = res.get("results") or []
            citations = retrieved
            refused = False
        else:
            res = answer_question(
                question=row["question"],
                limit=k,
                owner=owner,
                include_fixture=include_fixture,
            )
            retrieved = []
            citations = res.get("citations") or []
            refused = bool(res.get("refused"))
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        latencies_ms.append(elapsed_ms)

        if row["should_refuse"]:
            refusal_ok = True if retrieval_only else refused
            if not retrieval_only and refusal_ok:
                refusal_ok_count += 1
            hit_ok = None
            cite_ok = None
        else:
            answerable_total += 1
            pool = retrieved if retrieval_only else citations
            hit_ok = any(_doc_matches(item, row["expected_doc_ids"]) for item in pool)
            if hit_ok:
                hit_at_k_count += 1
            cite_ok = _citation_has_keywords(citations, row["expected_keywords"])
            if cite_ok:
                citation_ok_count += 1
            refusal_ok = True if retrieval_only else (not refused)
            if not retrieval_only and refusal_ok:
                refusal_ok_count += 1

        results.append({
            "index": idx,
            "question": row["question"],
            "should_refuse": row["should_refuse"],
            "hit_at_k": hit_ok,
            "citation_ok": cite_ok,
            "refusal_ok": refusal_ok,
            "latency_ms": elapsed_ms,
        })
        status = "HIT" if hit_ok else ("REFUSE_OK" if row["should_refuse"] and refusal_ok else "MISS")
        print(f"[{idx}/{len(questions)}] {status} ({elapsed_ms} ms) {row['question']}", flush=True)

    hit_rate = (hit_at_k_count / answerable_total * 100) if answerable_total else 0.0
    cite_rate = (citation_ok_count / answerable_total * 100) if answerable_total else 0.0
    refusal_rate = (
        (refusal_ok_count / len(questions) * 100)
        if (not retrieval_only and questions)
        else 0.0
    )
    p50_ms = statistics.median(latencies_ms) if latencies_ms else 0.0

    summary = {
        "total_questions": len(questions),
        "answerable_questions": answerable_total,
        "k": k,
        "retrieval_only": retrieval_only,
        "hit_at_k_pct": round(hit_rate, 1),
        "citation_accuracy_pct": round(cite_rate, 1),
        "refusal_correctness_pct": round(refusal_rate, 1),
        "p50_latency_ms": round(p50_ms, 1),
        "results": results,
    }
    print("\n=== Eval Summary ===")
    print(f"hit@{k}: {summary['hit_at_k_pct']}% ({hit_at_k_count}/{answerable_total})")
    print(f"citation_accuracy: {summary['citation_accuracy_pct']}% ({citation_ok_count}/{answerable_total})")
    if not retrieval_only:
        print(f"refusal_correctness: {summary['refusal_correctness_pct']}% ({refusal_ok_count}/{len(questions)})")
    print(f"p50_latency_ms: {summary['p50_latency_ms']}")
    return summary


def _parse_args() -> argparse.Namespace:
    cli = argparse.ArgumentParser()
    cli.add_argument("--csv", default=str(DEFAULT_CSV))
    cli.add_argument("--k", type=int, default=5)
    cli.add_argument("--owner", default=None)
    cli.add_argument("--limit", type=int, default=None)
    cli.add_argument("--retrieval-only", action="store_true")
    cli.add_argument("--no-fixture", action="store_true")
    return cli.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    run_eval(
        csv_path=Path(args.csv),
        k=args.k,
        owner=args.owner,
        include_fixture=not args.no_fixture,
        retrieval_only=args.retrieval_only,
        limit=args.limit,
    )
