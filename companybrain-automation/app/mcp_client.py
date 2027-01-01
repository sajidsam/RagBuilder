import asyncio
import ipaddress
import json
import os
import re
import shlex
import sys
import time
from urllib.parse import urlparse

_URL_PATTERN = re.compile(r"https?://[^\s<>'\"()\[\]{}]+", re.IGNORECASE)
_TRAILING_PUNCT = ".,;:!?)]}>\"'"


def is_mcp_enabled() -> bool:
    raw = os.getenv("MCP_ENABLED", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def get_mcp_server_name() -> str:
    return os.getenv("MCP_SERVER_NAME", "fetch").strip() or "fetch"


def get_max_tool_calls() -> int:
    raw = os.getenv("MCP_MAX_TOOL_CALLS", "2").strip()
    try:
        value = int(raw)
    except ValueError:
        return 2
    return max(1, min(value, 5))


def build_mcp_config() -> dict:
    server_name = get_mcp_server_name()
    command = os.getenv("MCP_FETCH_COMMAND", "").strip() or sys.executable
    raw_args = os.getenv("MCP_FETCH_ARGS", "-m mcp_server_fetch").strip()
    args = shlex.split(raw_args) if raw_args else ["-m", "mcp_server_fetch"]
    return {
        "mcpServers": {
            server_name: {
                "command": command,
                "args": args,
            }
        }
    }


def _is_safe_public_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "0.0.0.0"} or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        pass
    return True


def extract_urls(text: str, max_urls: int | None = None) -> list[str]:
    limit = max_urls if max_urls is not None else get_max_tool_calls()
    urls: list[str] = []
    for match in _URL_PATTERN.findall(text or ""):
        cleaned = match.rstrip(_TRAILING_PUNCT)
        if cleaned and _is_safe_public_url(cleaned) and cleaned not in urls:
            urls.append(cleaned)
            if len(urls) >= limit:
                break
    return urls


def _stringify_tool_result(result) -> str:
    if result is None:
        return ""
    if isinstance(result, str):
        return result.strip()
    if isinstance(result, list):
        parts: list[str] = []
        for item in result:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            else:
                parts.append(str(item))
        return "\n".join(parts).strip()
    return str(result).strip()


def _log_mcp_call(
    server_name: str,
    tool_name: str,
    url: str,
    latency_ms: float,
    status: str,
    error: str | None = None,
) -> dict:
    entry: dict = {
        "event": "mcp_tool_call",
        "server_name": server_name,
        "tool_name": tool_name,
        "url": url,
        "latency_ms": round(latency_ms, 1),
        "status": status,
    }
    if error:
        entry["error"] = error
    print(json.dumps(entry), flush=True)
    return entry


async def _fetch_urls_async(urls: list[str], max_length: int = 4000) -> dict:
    from langchain.mcp import MCPAdapter

    server_name = get_mcp_server_name()
    max_calls = get_max_tool_calls()
    targets = [u for u in urls if _is_safe_public_url(u)][:max_calls]
    if not targets:
        return {
            "server_name": server_name,
            "tool_calls": [],
            "chunks": [],
        }

    tool_calls: list[dict] = []
    chunks: list[dict] = []

    async with MCPAdapter(build_mcp_config()) as adapter:
        tools = await adapter.list_tools()
        fetch_tool = next(
            (
                t
                for t in tools
                if t.name == "fetch" or t.name.endswith("_fetch") or t.name.endswith("fetch")
            ),
            None,
        )
        if fetch_tool is None:
            available = [t.name for t in tools]
            entry = _log_mcp_call(
                server_name=server_name,
                tool_name="fetch",
                url=targets[0],
                latency_ms=0.0,
                status="error",
                error=f"fetch tool not found; available={available}",
            )
            return {
                "server_name": server_name,
                "tool_calls": [entry],
                "chunks": [],
            }

        for idx, url in enumerate(targets, start=1):
            started = time.perf_counter()
            try:
                raw_result = await fetch_tool.ainvoke({"url": url, "max_length": max_length})
                latency_ms = (time.perf_counter() - started) * 1000
                text = _stringify_tool_result(raw_result)
                entry = _log_mcp_call(
                    server_name=server_name,
                    tool_name=fetch_tool.name,
                    url=url,
                    latency_ms=latency_ms,
                    status="ok",
                )
                tool_calls.append(entry)
                if text:
                    host = urlparse(url).netloc or url
                    chunks.append(
                        {
                            "chunk_id": f"mcp:{server_name}:{idx}",
                            "source_id": url,
                            "doc": url,
                            "title": f"Web: {host}",
                            "url": url,
                            "page": 1,
                            "pages": [1],
                            "headings": [f"MCP {server_name}"],
                            "snippet": text[:max_length],
                            "mime": "text/html",
                            "owner": "mcp",
                            "source_type": "mcp",
                            "score": None,
                        }
                    )
            except Exception as exc:
                latency_ms = (time.perf_counter() - started) * 1000
                entry = _log_mcp_call(
                    server_name=server_name,
                    tool_name=fetch_tool.name,
                    url=url,
                    latency_ms=latency_ms,
                    status="error",
                    error=str(exc),
                )
                tool_calls.append(entry)

    return {
        "server_name": server_name,
        "tool_calls": tool_calls,
        "chunks": chunks,
    }


def fetch_urls_via_mcp(urls: list[str], max_length: int = 4000) -> dict:
    if not is_mcp_enabled() or not urls:
        return {
            "server_name": get_mcp_server_name(),
            "tool_calls": [],
            "chunks": [],
        }
    return asyncio.run(_fetch_urls_async(urls, max_length=max_length))


def get_mcp_status() -> dict:
    return {
        "enabled": is_mcp_enabled(),
        "server_name": get_mcp_server_name(),
        "transport": "stdio",
        "max_tool_calls": get_max_tool_calls(),
    }
