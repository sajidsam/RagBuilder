import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_database_url() -> str:
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    user = os.getenv("POSTGRES_USER", "postgres").strip()
    password = os.getenv("POSTGRES_PASSWORD", "postgres").strip()
    host = "postgres" if Path("/.dockerenv").exists() else "localhost"
    db_name = os.getenv("POSTGRES_DB", "companybrain").strip()
    return f"postgresql://{user}:{password}@{host}:5432/{db_name}"


def get_connection() -> psycopg.Connection:
    return psycopg.connect(get_database_url(), row_factory=dict_row)


def init_db() -> None:
    ddl = (
        "CREATE TABLE IF NOT EXISTS documents ("
        " source_id TEXT PRIMARY KEY,"
        " drive_file_id TEXT,"
        " source_type TEXT NOT NULL CHECK (source_type IN ('drive', 'fixture', 'upload')),"
        " revision TEXT NOT NULL DEFAULT '',"
        " path TEXT NOT NULL,"
        " mime TEXT NOT NULL DEFAULT '',"
        " owner TEXT NOT NULL DEFAULT 'default',"
        " acl TEXT[] NOT NULL DEFAULT ARRAY['default']::TEXT[],"
        " pages INTEGER[] NOT NULL DEFAULT ARRAY[]::INTEGER[],"
        " checksum TEXT NOT NULL,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),"
        " updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
        ");"
        "CREATE INDEX IF NOT EXISTS idx_documents_checksum ON documents (checksum);"
        "CREATE INDEX IF NOT EXISTS idx_documents_owner ON documents (owner);"
        "CREATE INDEX IF NOT EXISTS idx_documents_acl ON documents USING GIN (acl);"
        "CREATE TABLE IF NOT EXISTS chunks ("
        " chunk_id TEXT PRIMARY KEY,"
        " source_id TEXT NOT NULL REFERENCES documents(source_id) ON DELETE CASCADE,"
        " chunk_index INTEGER NOT NULL,"
        " page INTEGER NOT NULL DEFAULT 1,"
        " pages INTEGER[] NOT NULL DEFAULT ARRAY[1]::INTEGER[],"
        " headings TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],"
        " text TEXT NOT NULL,"
        " search_vector TSVECTOR NOT NULL,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
        ");"
        "CREATE INDEX IF NOT EXISTS idx_chunks_source_id ON chunks (source_id);"
        "CREATE INDEX IF NOT EXISTS idx_chunks_page ON chunks (page);"
        "CREATE INDEX IF NOT EXISTS idx_chunks_search_vector ON chunks USING GIN (search_vector);"
        "CREATE TABLE IF NOT EXISTS sync_state ("
        " source_key TEXT PRIMARY KEY,"
        " cursor TEXT,"
        " updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
        ");"
        "CREATE TABLE IF NOT EXISTS embedding_cache ("
        " content_hash TEXT NOT NULL,"
        " model_name TEXT NOT NULL,"
        " embedding DOUBLE PRECISION[] NOT NULL,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),"
        " PRIMARY KEY (content_hash, model_name)"
        ");"
        "CREATE TABLE IF NOT EXISTS users ("
        " user_id TEXT PRIMARY KEY,"
        " email TEXT UNIQUE NOT NULL,"
        " name TEXT NOT NULL DEFAULT '',"
        " password_hash TEXT,"
        " auth_provider TEXT NOT NULL CHECK (auth_provider IN ('local', 'google', 'both')),"
        " google_sub TEXT UNIQUE,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),"
        " updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
        ");"
        "CREATE TABLE IF NOT EXISTS sessions ("
        " token_hash TEXT PRIMARY KEY,"
        " user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,"
        " expires_at TIMESTAMPTZ NOT NULL,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
        ");"
        "CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions (user_id);"
        "CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions (expires_at);"
        "CREATE TABLE IF NOT EXISTS query_logs ("
        " trace_id TEXT PRIMARY KEY,"
        " question TEXT NOT NULL,"
        " owner TEXT NOT NULL DEFAULT 'default',"
        " latency_ms DOUBLE PRECISION NOT NULL,"
        " token_count INTEGER NOT NULL DEFAULT 0,"
        " model TEXT NOT NULL DEFAULT '',"
        " provider TEXT NOT NULL DEFAULT '',"
        " retrieved_chunk_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],"
        " citation_count INTEGER NOT NULL DEFAULT 0,"
        " missing_citation BOOLEAN NOT NULL DEFAULT FALSE,"
        " refused BOOLEAN NOT NULL DEFAULT FALSE,"
        " rate_limit_hits INTEGER NOT NULL DEFAULT 0,"
        " error_code TEXT,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
        ");"
        "CREATE INDEX IF NOT EXISTS idx_query_logs_created_at ON query_logs (created_at DESC);"
        "CREATE INDEX IF NOT EXISTS idx_query_logs_provider ON query_logs (provider);"
    )
    with get_connection() as conn:
        with conn.transaction():
            conn.execute(ddl)


def count_documents() -> int:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM documents").fetchone()
    return int(row["cnt"]) if row else 0


def get_existing_checksums(source_type: str | None = None) -> dict[str, str]:
    query = "SELECT source_id, checksum FROM documents"
    params: tuple = ()
    if source_type:
        query += " WHERE source_type = %s"
        params = (source_type,)
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return {row["source_id"]: row["checksum"] for row in rows}


def get_document_by_checksum(checksum: str, owner: str | None = None) -> dict | None:
    conditions = ["checksum = %s"]
    params: list = [checksum]
    if owner:
        conditions.append("(owner = %s OR %s = ANY(acl))")
        params.extend([owner, owner])
    where_clause = " AND ".join(conditions)
    query = (
        "SELECT source_id, drive_file_id, source_type, revision, path, mime,"
        " owner, acl, pages, checksum, created_at, updated_at"
        " FROM documents"
        f" WHERE {where_clause}"
        " LIMIT 1"
    )
    with get_connection() as conn:
        return conn.execute(query, tuple(params)).fetchone()


def get_document_by_source_id(source_id: str) -> dict | None:
    query = (
        "SELECT source_id, drive_file_id, source_type, revision, path, mime,"
        " owner, acl, pages, checksum, created_at, updated_at"
        " FROM documents"
        " WHERE source_id = %s"
        " LIMIT 1"
    )
    with get_connection() as conn:
        return conn.execute(query, (source_id,)).fetchone()


def upsert_document_and_chunks(doc_info: dict, chunks: list[dict]) -> None:
    upsert_doc_sql = (
        "INSERT INTO documents ("
        " source_id, drive_file_id, source_type, revision, path,"
        " mime, owner, acl, pages, checksum, updated_at"
        ") VALUES ("
        " %(source_id)s, %(drive_file_id)s, %(source_type)s, %(revision)s, %(path)s,"
        " %(mime)s, %(owner)s, %(acl)s, %(pages)s, %(checksum)s, NOW()"
        ") ON CONFLICT (source_id) DO UPDATE SET"
        " drive_file_id = EXCLUDED.drive_file_id,"
        " source_type = EXCLUDED.source_type,"
        " revision = EXCLUDED.revision,"
        " path = EXCLUDED.path,"
        " mime = EXCLUDED.mime,"
        " owner = EXCLUDED.owner,"
        " acl = EXCLUDED.acl,"
        " pages = EXCLUDED.pages,"
        " checksum = EXCLUDED.checksum,"
        " updated_at = NOW()"
    )
    insert_chunk_sql = (
        "INSERT INTO chunks (chunk_id, source_id, chunk_index, page, pages, headings, text, search_vector)"
        " VALUES ("
        " %(chunk_id)s, %(source_id)s, %(chunk_index)s, %(page)s, %(pages)s, %(headings)s, %(text)s,"
        " to_tsvector('english', array_to_string(%(headings)s::TEXT[], ' ') || ' ' || %(text)s)"
        ")"
    )
    with get_connection() as conn:
        with conn.transaction():
            conn.execute(upsert_doc_sql, doc_info)
            conn.execute("DELETE FROM chunks WHERE source_id = %s", (doc_info["source_id"],))
            if chunks:
                with conn.cursor() as cur:
                    cur.executemany(insert_chunk_sql, chunks)


def delete_documents(source_ids: list[str]) -> int:
    if not source_ids:
        return 0
    with get_connection() as conn:
        with conn.transaction():
            cur = conn.execute(
                "DELETE FROM documents WHERE source_id = ANY(%s)",
                (source_ids,),
            )
            return cur.rowcount


def list_documents(
    owner: str | None = None,
    source_type: str | None = None,
    include_fixture: bool = False,
) -> list[dict]:
    conditions: list[str] = []
    params: list = []
    if owner:
        if include_fixture:
            conditions.append("(d.owner = %s OR %s = ANY(d.acl) OR d.source_type = 'fixture')")
        else:
            conditions.append("(d.owner = %s OR %s = ANY(d.acl))")
        params.extend([owner, owner])
    if source_type:
        conditions.append("d.source_type = %s")
        params.append(source_type)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = (
        "SELECT d.source_id, d.drive_file_id, d.source_type, d.revision, d.path,"
        " d.mime, d.owner, d.acl, d.pages, d.checksum,"
        " d.created_at, d.updated_at, COUNT(c.chunk_id) AS chunk_count"
        " FROM documents d"
        " LEFT JOIN chunks c ON c.source_id = d.source_id"
        f" {where_clause}"
        " GROUP BY d.source_id"
        " ORDER BY d.path ASC"
    )
    with get_connection() as conn:
        return conn.execute(query, tuple(params)).fetchall()


def is_document_accessible(
    source_id: str,
    owner: str,
    include_fixture: bool = True,
) -> bool:
    if include_fixture:
        sql = (
            "SELECT 1 FROM documents"
            " WHERE source_id = %s"
            " AND (owner = %s OR %s = ANY(acl) OR source_type = 'fixture')"
            " LIMIT 1"
        )
    else:
        sql = (
            "SELECT 1 FROM documents WHERE source_id = %s AND (owner = %s OR %s = ANY(acl)) LIMIT 1"
        )
    with get_connection() as conn:
        return conn.execute(sql, (source_id, owner, owner)).fetchone() is not None


def get_document_chunks(source_id: str, page: int | None = None) -> list[dict]:
    conditions = ["source_id = %s"]
    params: list = [source_id]
    if page is not None:
        conditions.append("page = %s")
        params.append(page)
    where_clause = " AND ".join(conditions)
    query = (
        "SELECT chunk_id, source_id, chunk_index, page, pages, headings, text, created_at"
        " FROM chunks"
        f" WHERE {where_clause}"
        " ORDER BY chunk_index ASC"
    )
    with get_connection() as conn:
        return conn.execute(query, tuple(params)).fetchall()


def keyword_search(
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

    conditions = ["c.search_vector @@ q"]
    params: list = [cleaned]
    if owner:
        if include_fixture:
            conditions.append("(d.owner = %s OR %s = ANY(d.acl) OR d.source_type = 'fixture')")
        else:
            conditions.append("(d.owner = %s OR %s = ANY(d.acl))")
        params.extend([owner, owner])
    if mime:
        conditions.append("d.mime = %s")
        params.append(mime)
    if folder:
        prefix = folder.strip("/")
        conditions.append("d.path LIKE %s")
        params.append(f"{prefix}/%")
    if date_from:
        conditions.append("d.updated_at >= %s::date")
        params.append(date_from)
    if date_to:
        conditions.append("d.updated_at < (%s::date + INTERVAL '1 day')")
        params.append(date_to)

    params.append(limit)
    where_clause = " AND ".join(conditions)
    sql = (
        "SELECT c.chunk_id,"
        " c.source_id,"
        " d.path AS doc,"
        " c.page,"
        " c.pages,"
        " c.headings,"
        " c.text AS snippet,"
        " d.mime,"
        " d.owner,"
        " d.source_type,"
        " ts_rank_cd(c.search_vector, q) AS score"
        " FROM chunks c"
        " JOIN documents d ON d.source_id = c.source_id"
        " CROSS JOIN plainto_tsquery('english', %s) AS q"
        f" WHERE {where_clause}"
        " ORDER BY score DESC, c.page ASC"
        " LIMIT %s"
    )
    with get_connection() as conn:
        return conn.execute(sql, tuple(params)).fetchall()


def get_sync_cursor(source_key: str) -> str | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT cursor FROM sync_state WHERE source_key = %s",
            (source_key,),
        ).fetchone()
    return row["cursor"] if row else None


def save_sync_cursor(source_key: str, cursor: str | None) -> None:
    sql = (
        "INSERT INTO sync_state (source_key, cursor, updated_at)"
        " VALUES (%s, %s, NOW())"
        " ON CONFLICT (source_key) DO UPDATE SET"
        " cursor = EXCLUDED.cursor,"
        " updated_at = NOW()"
    )
    with get_connection() as conn:
        with conn.transaction():
            conn.execute(sql, (source_key, cursor))


def get_cached_embeddings(
    content_hashes: list[str],
    model_name: str,
) -> dict[str, list[float]]:
    if not content_hashes:
        return {}
    sql = (
        "SELECT content_hash, embedding"
        " FROM embedding_cache"
        " WHERE model_name = %s AND content_hash = ANY(%s)"
    )
    with get_connection() as conn:
        rows = conn.execute(sql, (model_name, content_hashes)).fetchall()
    return {row["content_hash"]: list(row["embedding"]) for row in rows}


def save_cached_embeddings(
    entries: list[tuple[str, str, list[float]]],
) -> None:
    if not entries:
        return
    sql = (
        "INSERT INTO embedding_cache (content_hash, model_name, embedding)"
        " VALUES (%s, %s, %s)"
        " ON CONFLICT (content_hash, model_name) DO NOTHING"
    )
    with get_connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.executemany(sql, entries)


def get_accessible_source_ids(
    owner: str | None = None,
    mime: str | None = None,
    folder: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    include_fixture: bool = False,
) -> list[str]:
    conditions: list[str] = []
    params: list = []
    if owner:
        if include_fixture:
            conditions.append("(owner = %s OR %s = ANY(acl) OR source_type = 'fixture')")
        else:
            conditions.append("(owner = %s OR %s = ANY(acl))")
        params.extend([owner, owner])
    if mime:
        conditions.append("mime = %s")
        params.append(mime)
    if folder:
        prefix = folder.strip("/")
        if prefix:
            conditions.append("path LIKE %s")
            params.append(f"{prefix}/%")
    if date_from:
        conditions.append("updated_at >= %s::date")
        params.append(date_from)
    if date_to:
        conditions.append("updated_at < (%s::date + INTERVAL '1 day')")
        params.append(date_to)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"SELECT source_id FROM documents {where_clause}"
    with get_connection() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return [row["source_id"] for row in rows]


def get_all_chunks_for_indexing() -> list[dict]:
    sql = (
        "SELECT c.chunk_id, c.source_id, c.chunk_index, c.page, c.pages, c.headings, c.text,"
        " d.path AS source, d.mime, d.owner, d.acl, d.source_type, d.updated_at"
        " FROM chunks c"
        " JOIN documents d ON d.source_id = c.source_id"
        " ORDER BY d.path ASC, c.chunk_index ASC"
    )
    with get_connection() as conn:
        return conn.execute(sql).fetchall()


def get_user_by_email(email: str, include_password: bool = False) -> dict | None:
    cols = "user_id, email, name, auth_provider, google_sub, created_at, updated_at"
    if include_password:
        cols += ", password_hash"
    with get_connection() as conn:
        return conn.execute(
            f"SELECT {cols} FROM users WHERE email = %s LIMIT 1",
            (email,),
        ).fetchone()


def get_user_by_google_sub(google_sub: str) -> dict | None:
    with get_connection() as conn:
        return conn.execute(
            "SELECT user_id, email, name, auth_provider, google_sub, created_at, updated_at"
            " FROM users WHERE google_sub = %s LIMIT 1",
            (google_sub,),
        ).fetchone()


def create_user(
    user_id: str,
    email: str,
    name: str,
    password_hash: str | None,
    auth_provider: str = "local",
    google_sub: str | None = None,
) -> dict:
    sql = (
        "INSERT INTO users (user_id, email, name, password_hash, auth_provider, google_sub)"
        " VALUES (%s, %s, %s, %s, %s, %s)"
        " RETURNING user_id, email, name, auth_provider, google_sub, created_at, updated_at"
    )
    with get_connection() as conn:
        with conn.transaction():
            return conn.execute(
                sql,
                (user_id, email, name, password_hash, auth_provider, google_sub),
            ).fetchone()


def upsert_google_user(
    user_id: str,
    email: str,
    name: str,
    google_sub: str,
) -> dict:
    existing_sub = get_user_by_google_sub(google_sub)
    if existing_sub:
        return existing_sub

    existing_email = get_user_by_email(email)
    if existing_email:
        new_provider = (
            "both"
            if existing_email["auth_provider"] == "local"
            else existing_email["auth_provider"]
        )
        sql = (
            "UPDATE users SET google_sub = %s, auth_provider = %s,"
            " name = CASE WHEN name = '' THEN %s ELSE name END, updated_at = NOW()"
            " WHERE user_id = %s"
            " RETURNING user_id, email, name, auth_provider, google_sub, created_at, updated_at"
        )
        with get_connection() as conn:
            with conn.transaction():
                return conn.execute(
                    sql,
                    (google_sub, new_provider, name, existing_email["user_id"]),
                ).fetchone()

    return create_user(
        user_id=user_id,
        email=email,
        name=name,
        password_hash=None,
        auth_provider="google",
        google_sub=google_sub,
    )


def create_session(token_hash: str, user_id: str, expires_at) -> None:
    with get_connection() as conn:
        with conn.transaction():
            conn.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
                (token_hash, user_id, expires_at),
            )


def get_user_by_session_token_hash(token_hash: str) -> dict | None:
    sql = (
        "SELECT u.user_id, u.email, u.name, u.auth_provider, u.google_sub,"
        " u.created_at, u.updated_at"
        " FROM sessions s"
        " JOIN users u ON u.user_id = s.user_id"
        " WHERE s.token_hash = %s AND s.expires_at > NOW()"
        " LIMIT 1"
    )
    with get_connection() as conn:
        return conn.execute(sql, (token_hash,)).fetchone()


def delete_session(token_hash: str) -> None:
    with get_connection() as conn:
        with conn.transaction():
            conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))


def insert_query_log(entry: dict) -> None:
    sql = (
        "INSERT INTO query_logs ("
        " trace_id, question, owner, latency_ms, token_count, model, provider,"
        " retrieved_chunk_ids, citation_count, missing_citation, refused,"
        " rate_limit_hits, error_code"
        ") VALUES ("
        " %(trace_id)s, %(question)s, %(owner)s, %(latency_ms)s, %(token_count)s,"
        " %(model)s, %(provider)s, %(retrieved_chunk_ids)s, %(citation_count)s,"
        " %(missing_citation)s, %(refused)s, %(rate_limit_hits)s, %(error_code)s"
        ") ON CONFLICT (trace_id) DO NOTHING"
    )
    with get_connection() as conn:
        with conn.transaction():
            conn.execute(sql, entry)


def get_ops_summary(limit: int = 50) -> dict:
    recent_sql = (
        "SELECT trace_id, question, owner, latency_ms, token_count, model, provider,"
        " array_length(retrieved_chunk_ids, 1) AS retrieval_count,"
        " retrieved_chunk_ids, citation_count, missing_citation, refused,"
        " rate_limit_hits, error_code, created_at"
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
    with get_connection() as conn:
        recent = conn.execute(recent_sql, (limit,)).fetchall()
        stats = conn.execute(stats_sql, (limit,)).fetchone() or {}
        providers = conn.execute(provider_sql, (limit,)).fetchall()
    for row in recent:
        if row.get("retrieval_count") is None:
            row["retrieval_count"] = 0
    return {
        "total_questions": int(stats.get("total_questions") or 0),
        "p50_latency_ms": round(float(stats.get("p50_latency_ms") or 0), 1),
        "avg_tokens": round(float(stats.get("avg_tokens") or 0), 1),
        "avg_retrieval_count": round(float(stats.get("avg_retrieval_count") or 0), 2),
        "missing_citation_count": int(stats.get("missing_citation_count") or 0),
        "total_429_count": int(stats.get("total_429_count") or 0),
        "providers": providers,
        "recent_questions": recent,
    }
