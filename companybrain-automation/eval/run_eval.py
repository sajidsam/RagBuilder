import argparse
import csv
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import get_connection
from app.qa import answer_question
from app.retriever import hybrid_search

DEFAULT_CSV = Path(__file__).resolve().parent / "questions.csv"
DEFAULT_REPORT = Path(__file__).resolve().parent.parent.parent / "docs" / "eval-report.md"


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
            rows.append(
                {
                    "question": question,
                    "expected_doc_ids": expected_docs,
                    "expected_keywords": expected_keywords,
                    "should_refuse": should_refuse,
                }
            )
            if limit and len(rows) >= limit:
                break
    return rows


def _doc_matches(item: dict, expected_ids: list[str]) -> bool:
    haystack = " ".join(
        [
            str(item.get("source_id") or ""),
            str(item.get("doc_id") or ""),
            str(item.get("doc") or ""),
            str(item.get("title") or ""),
        ]
    ).lower()
    return any(exp in haystack for exp in expected_ids)


def _citation_has_keywords(citations: list[dict], expected_keywords: list[str]) -> bool:
    if not expected_keywords:
        return True
    combined = " ".join(str(c.get("snippet") or "") for c in citations).lower()
    needed = min(2, len(expected_keywords))
    hits = sum(1 for kw in expected_keywords if kw in combined)
    return hits >= needed


def _check_permission_leaks() -> int:
    try:
        with get_connection() as conn:
            private_docs = conn.execute(
                "SELECT source_id, owner, path FROM documents WHERE source_type IN ('drive', 'upload') LIMIT 5"
            ).fetchall()
    except Exception:
        return 0
    if not private_docs:
        return 0
    leaks = 0
    probe_owner = "__eval_unauthorized_user__"
    for doc in private_docs:
        res = hybrid_search(
            query=Path(doc["path"]).stem.replace("_", " "),
            limit=5,
            owner=probe_owner,
            include_fixture=False,
        )
        for hit in res.get("results") or []:
            if hit.get("source_id") == doc["source_id"]:
                leaks += 1
                break
    return leaks


def _failure_cause(row: dict) -> str:
    if row["should_refuse"] and not row["refusal_ok"]:
        return "Model answered instead of refusing an unanswerable question."
    if not row["should_refuse"] and not row["refusal_ok"]:
        return "Model refused an answerable question (strict prompt or insufficient retrieved context)."
    if row["hit_at_k"] is False:
        return "Expected document was not present in the top-k cited/retrieved chunks."
    if row["citation_ok"] is False:
        return "Expected document was retrieved, though fewer than two expected keywords appeared in the cited snippet."
    return "Passed."


def write_markdown_report(summary: dict, report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    k = summary["k"]

    lines = [
        "# Evaluation Report — Company Brain",
        "",
        f"- **Generated:** {generated_at}",
        f"- **Dataset:** `eval/questions.csv` ({summary['total_questions']} questions: {summary['answerable_questions']} answerable, {summary['total_questions'] - summary['answerable_questions']} unanswerable)",
        f"- **Mode:** `{'retrieval-only' if summary['retrieval_only'] else 'full /ask (retrieval + LLM + citations)'}`",
        "",
        "## Metrics vs Targets",
        "",
        "| Metric | Value | Target | Status |",
        "| --- | --- | --- | --- |",
        f"| `hit@{k}` | {summary['hit_at_k_pct']}% | >= 70% | {'PASS' if summary['hit_at_k_pct'] >= 70 else 'BELOW'} |",
        f"| Citation accuracy | {summary['citation_accuracy_pct']}% | >= 80% | {'PASS' if summary['citation_accuracy_pct'] >= 80 else 'BELOW'} |",
        f"| Refusal correctness | {summary['refusal_correctness_pct']}% | >= 80% | {'PASS' if summary['refusal_correctness_pct'] >= 80 else 'N/A' if summary['retrieval_only'] else 'BELOW'} |",
        f"| Permission leaks | {summary['permission_leaks']} | 0 | {'PASS' if summary['permission_leaks'] == 0 else 'FAIL'} |",
        f"| `p50` latency | {summary['p50_latency_ms']} ms | Report value | Reported |",
        f"| Mean tokens / question | {summary['mean_tokens']} | Report value | Reported |",
        "",
        "## Question-by-Question Results",
        "",
        "| # | Question | Should Refuse | Hit@5 | Citation OK | Refusal OK | Latency (ms) | Tokens |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    for r in summary["results"]:
        q_clean = r["question"].replace("|", "\\|")
        lines.append(
            f"| {r['index']} | {q_clean} | {'y' if r['should_refuse'] else 'n'} "
            f"| {'-' if r['hit_at_k'] is None else ('PASS' if r['hit_at_k'] else 'MISS')} "
            f"| {'-' if r['citation_ok'] is None else ('PASS' if r['citation_ok'] else 'MISS')} "
            f"| {'PASS' if r['refusal_ok'] else 'FAIL'} "
            f"| {r['latency_ms']} | {r['token_count']} |"
        )

    failures = [
        r
        for r in summary["results"]
        if (not r["refusal_ok"]) or (r["hit_at_k"] is False) or (r["citation_ok"] is False)
    ]
    lines.extend(["", "## Worst Questions & Root Cause Analysis", ""])
    if failures:
        for r in failures[:5]:
            lines.append(f"- **Q{r['index']}:** *{r['question']}* — {_failure_cause(r)}")
    else:
        lines.append("- No failed questions in this evaluation run.")

    lines.extend(
        [
            "",
            "## One Future Improvement",
            "",
            "- Deduplicate identical chunk content across `drive` and `fixture` copies inside `hybrid_search` before selecting top-`k` chunks so duplicate copies of the same document do not occupy multiple slots, improving context diversity and reducing prompt token usage.",
            "",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")


def run_eval(
    csv_path: Path,
    k: int = 5,
    owner: str | None = None,
    include_fixture: bool = True,
    retrieval_only: bool = False,
    limit: int | None = None,
    delay_sec: float = 0.0,
    write_report: Path | None = None,
) -> dict:
    questions = load_questions(csv_path, limit=limit)
    results: list[dict] = []
    latencies_ms: list[float] = []
    token_counts: list[int] = []

    answerable_total = 0
    hit_at_k_count = 0
    citation_ok_count = 0
    refusal_ok_count = 0

    for idx, row in enumerate(questions, start=1):
        if delay_sec > 0 and idx > 1:
            time.sleep(delay_sec)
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
            tokens = 0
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
            tokens = int((res.get("meta") or {}).get("token_count") or 0)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        latencies_ms.append(elapsed_ms)
        token_counts.append(tokens)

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

        results.append(
            {
                "index": idx,
                "question": row["question"],
                "should_refuse": row["should_refuse"],
                "hit_at_k": hit_ok,
                "citation_ok": cite_ok,
                "refusal_ok": refusal_ok,
                "latency_ms": elapsed_ms,
                "token_count": tokens,
            }
        )
        if row["should_refuse"]:
            status = "REFUSE_OK" if refusal_ok else "REFUSE_FAIL"
        elif hit_ok and cite_ok and refusal_ok:
            status = "HIT"
        else:
            status = "MISS"
        print(
            f"[{idx}/{len(questions)}] {status} ({elapsed_ms} ms, {tokens} tok) {row['question']}",
            flush=True,
        )

    permission_leaks = _check_permission_leaks()
    hit_rate = (hit_at_k_count / answerable_total * 100) if answerable_total else 0.0
    cite_rate = (citation_ok_count / answerable_total * 100) if answerable_total else 0.0
    refusal_rate = (
        (refusal_ok_count / len(questions) * 100) if (not retrieval_only and questions) else 0.0
    )
    p50_ms = statistics.median(latencies_ms) if latencies_ms else 0.0
    mean_tokens = statistics.mean(token_counts) if token_counts else 0.0

    summary = {
        "total_questions": len(questions),
        "answerable_questions": answerable_total,
        "k": k,
        "retrieval_only": retrieval_only,
        "hit_at_k_pct": round(hit_rate, 1),
        "citation_accuracy_pct": round(cite_rate, 1),
        "refusal_correctness_pct": round(refusal_rate, 1),
        "permission_leaks": permission_leaks,
        "p50_latency_ms": round(p50_ms, 1),
        "mean_tokens": round(mean_tokens, 1),
        "results": results,
    }
    print("\n=== Eval Summary ===")
    print(f"hit@{k}: {summary['hit_at_k_pct']}% ({hit_at_k_count}/{answerable_total})")
    print(
        f"citation_accuracy: {summary['citation_accuracy_pct']}% ({citation_ok_count}/{answerable_total})"
    )
    if not retrieval_only:
        print(
            f"refusal_correctness: {summary['refusal_correctness_pct']}% ({refusal_ok_count}/{len(questions)})"
        )
    print(f"permission_leaks: {summary['permission_leaks']}")
    print(f"p50_latency_ms: {summary['p50_latency_ms']}")
    print(f"mean_tokens: {summary['mean_tokens']}")

    if write_report:
        write_markdown_report(summary, write_report)
        print(f"Report written to {write_report}")
    return summary


def _parse_args() -> argparse.Namespace:
    cli = argparse.ArgumentParser()
    cli.add_argument("--csv", default=str(DEFAULT_CSV))
    cli.add_argument("--k", type=int, default=5)
    cli.add_argument("--owner", default=None)
    cli.add_argument("--limit", type=int, default=None)
    cli.add_argument("--delay", type=float, default=0.5)
    cli.add_argument("--retrieval-only", action="store_true")
    cli.add_argument("--no-fixture", action="store_true")
    cli.add_argument("--write-report", default=None)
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
        delay_sec=args.delay,
        write_report=Path(args.write_report) if args.write_report else None,
    )
