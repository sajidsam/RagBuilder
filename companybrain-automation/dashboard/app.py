import os

import pandas as pd
import psycopg
import streamlit as st
from psycopg.rows import dict_row

st.set_page_config(page_title="Company Brain Ops", layout="wide")


def get_database_url() -> str:
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    user = os.getenv("POSTGRES_USER", "postgres").strip()
    password = os.getenv("POSTGRES_PASSWORD", "postgres").strip()
    host = os.getenv("POSTGRES_HOST", "postgres").strip()
    db_name = os.getenv("POSTGRES_DB", "companybrain").strip()
    return f"postgresql://{user}:{password}@{host}:5432/{db_name}"


def load_summary(limit: int = 50) -> dict:
    recent_sql = (
        "SELECT created_at, trace_id, question, provider, model,"
        " COALESCE(array_length(retrieved_chunk_ids, 1), 0) AS retrieval_count,"
        " citation_count, missing_citation, refused, latency_ms, token_count,"
        " rate_limit_hits, error_code"
        " FROM query_logs"
        " ORDER BY created_at DESC"
        " LIMIT %s"
    )
    stats_sql = (
        "SELECT COUNT(*) AS total_questions,"
        " COALESCE(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY latency_ms), 0) AS p50_latency_ms,"
        " COALESCE(AVG(token_count), 0) AS avg_tokens,"
        " COALESCE(AVG(COALESCE(array_length(retrieved_chunk_ids, 1), 0)), 0) AS avg_retrieval_count,"
        " COALESCE(SUM(CASE WHEN missing_citation THEN 1 ELSE 0 END), 0) AS missing_citation_count,"
        " COALESCE(SUM(rate_limit_hits), 0) AS total_429_count"
        " FROM (SELECT * FROM query_logs ORDER BY created_at DESC LIMIT %s) AS recent"
    )
    provider_sql = (
        "SELECT provider,"
        " COUNT(*) AS api_calls,"
        " COALESCE(SUM(rate_limit_hits), 0) AS rate_limit_429,"
        " COALESCE(SUM(CASE WHEN error_code IS NOT NULL THEN 1 ELSE 0 END), 0) AS error_count"
        " FROM (SELECT * FROM query_logs ORDER BY created_at DESC LIMIT %s) AS recent"
        " WHERE provider <> ''"
        " GROUP BY provider"
        " ORDER BY api_calls DESC"
    )
    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        recent = conn.execute(recent_sql, (limit,)).fetchall()
        stats = conn.execute(stats_sql, (limit,)).fetchone() or {}
        providers = conn.execute(provider_sql, (limit,)).fetchall()
    return {
        "recent": recent,
        "stats": stats,
        "providers": providers,
    }


st.title("Company Brain — Operations & Evaluation")
st.caption("Reads PostgreSQL query_logs (last 50 /ask requests).")

if st.button("Refresh"):
    st.rerun()

try:
    data = load_summary(50)
except Exception as exc:
    st.error(f"Could not read query_logs from PostgreSQL: {exc}")
    st.stop()

stats = data["stats"]
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Questions (last 50)", int(stats.get("total_questions") or 0))
c2.metric("p50 Latency", f"{float(stats.get('p50_latency_ms') or 0):.0f} ms")
c3.metric("Avg Tokens / Q", f"{float(stats.get('avg_tokens') or 0):.0f}")
c4.metric("Missing Citations", int(stats.get("missing_citation_count") or 0))
c5.metric("429 Rate Limits", int(stats.get("total_429_count") or 0))

st.subheader("API & 429 Counts by Provider")
if data["providers"]:
    prov_df = pd.DataFrame(data["providers"])
    st.dataframe(prov_df, use_container_width=True, hide_index=True)
    st.bar_chart(prov_df.set_index("provider")[["api_calls", "rate_limit_429"]])
else:
    st.info("No provider calls logged yet.")

st.subheader("Last 50 Questions")
if data["recent"]:
    recent_df = pd.DataFrame(data["recent"])
    st.dataframe(recent_df, use_container_width=True, hide_index=True)
else:
    st.info("No questions logged yet. Ask a question in the app to populate logs.")
