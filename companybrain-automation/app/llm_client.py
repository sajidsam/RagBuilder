import os
import random
import time
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

SUPPORTED_PROVIDERS = ("gemini", "groq", "openrouter")
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
DEFAULT_OPENROUTER_MODEL = "nvidia/nemotron-3.5-lightning:free"
DEFAULT_EMBEDDING_MODEL = "models/gemini-embedding-001"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def _is_rate_limit_error(exc: Exception) -> bool:
    if getattr(exc, "status_code", None) == 429:
        return True
    response = getattr(exc, "response", None)
    if getattr(response, "status_code", None) == 429:
        return True
    text = str(exc).lower()
    return "429" in text or "resource_exhausted" in text or "rate limit" in text


def _retry_with_backoff(
    fn,
    max_attempts: int = 5,
    base_delay: float = 1.5,
    on_rate_limit=None,
):
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            is_rl = _is_rate_limit_error(exc)
            if is_rl and on_rate_limit is not None:
                on_rate_limit()
            if attempt == max_attempts - 1 or not is_rl:
                raise
            delay = base_delay * (2**attempt) + random.uniform(0.0, 0.75)
            time.sleep(delay)


def _has_key(provider: str) -> bool:
    if provider == "gemini":
        return bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())
    if provider == "groq":
        return bool((os.getenv("GROQ_API_KEY") or "").strip())
    if provider == "openrouter":
        return bool((os.getenv("OPENROUTER_API_KEY") or "").strip())
    return False


def _extract_token_count(response) -> int:
    usage = getattr(response, "usage_metadata", None)
    if isinstance(usage, dict) and usage:
        return int(
            usage.get("total_tokens")
            or (int(usage.get("input_tokens") or 0) + int(usage.get("output_tokens") or 0))
        )
    resp_meta = getattr(response, "response_metadata", None) or {}
    token_usage = resp_meta.get("token_usage") if isinstance(resp_meta, dict) else None
    if isinstance(token_usage, dict):
        return int(
            token_usage.get("total_tokens")
            or (
                int(token_usage.get("prompt_tokens") or 0)
                + int(token_usage.get("completion_tokens") or 0)
            )
        )
    return 0


def _extract_response_text(response) -> str:
    if getattr(response, "text", None):
        return response.text
    if isinstance(response.content, str):
        return response.content
    return str(response.content)


def get_provider_status() -> dict:
    active = (os.getenv("PROVIDER", "gemini") or "gemini").strip().lower()
    fallback = (os.getenv("FALLBACK_PROVIDER", "") or "").strip().lower() or None
    return {
        "active_provider": active,
        "fallback_provider": fallback,
        "supported_providers": list(SUPPORTED_PROVIDERS),
        "configured": {
            "gemini": _has_key("gemini"),
            "groq": _has_key("groq"),
            "openrouter": _has_key("openrouter"),
        },
        "models": {
            "gemini": (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip(),
            "groq": (os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL).strip(),
            "openrouter": (os.getenv("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL).strip(),
        },
        "embedding_model": (os.getenv("GEMINI_EMBEDDING_MODEL") or DEFAULT_EMBEDDING_MODEL).strip(),
    }


class LLMClient:
    def __init__(self, provider: str | None = None):
        self.provider = (provider or os.getenv("PROVIDER", "gemini")).strip().lower()
        if self.provider not in SUPPORTED_PROVIDERS:
            raise ValueError(
                f"Unsupported provider: {self.provider}. Expected one of {SUPPORTED_PROVIDERS}."
            )

        self.embedding_model = (
            os.getenv("GEMINI_EMBEDDING_MODEL") or DEFAULT_EMBEDDING_MODEL
        ).strip()

        if self.provider == "gemini":
            if not _has_key("gemini"):
                raise RuntimeError(
                    f"Missing GEMINI_API_KEY (or GOOGLE_API_KEY). Checked {ENV_PATH}"
                )
            self.model_name = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
            self.llm = init_chat_model(
                f"google_genai:{self.model_name}",
                timeout=30,
                max_retries=2,
            )
        elif self.provider == "groq":
            api_key = (os.getenv("GROQ_API_KEY") or "").strip()
            if not api_key:
                raise RuntimeError(f"Missing GROQ_API_KEY. Checked {ENV_PATH}")
            self.model_name = (os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL).strip()
            self.llm = ChatGroq(
                model=self.model_name,
                api_key=api_key,
                timeout=30.0,
                max_retries=0,
            )
        else:
            api_key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
            if not api_key:
                raise RuntimeError(f"Missing OPENROUTER_API_KEY. Checked {ENV_PATH}")
            self.model_name = (os.getenv("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL).strip()
            self.llm = ChatOpenAI(
                model=self.model_name,
                api_key=api_key,
                base_url=OPENROUTER_BASE_URL,
                timeout=30.0,
                max_retries=0,
            )

        self.embeddings = (
            GoogleGenerativeAIEmbeddings(model=self.embedding_model) if _has_key("gemini") else None
        )
        self.last_provider = self.provider
        self.last_model = self.model_name
        self.last_token_count = 0
        self.last_rate_limit_hits = 0

    def _chat_primary(self, prompt: str, system_prompt: str | None = None) -> tuple[str, int, int]:
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        rate_limit_hits = 0

        def _on_rl() -> None:
            nonlocal rate_limit_hits
            rate_limit_hits += 1

        response = _retry_with_backoff(
            lambda: self.llm.invoke(messages),
            on_rate_limit=_on_rl,
        )
        return _extract_response_text(response), _extract_token_count(response), rate_limit_hits

    def chat(self, prompt: str, system_prompt: str | None = None) -> str:
        try:
            reply, tokens, rl_hits = self._chat_primary(prompt, system_prompt=system_prompt)
            self.last_provider = self.provider
            self.last_model = self.model_name
            self.last_token_count = tokens
            self.last_rate_limit_hits = rl_hits
            return reply
        except Exception as exc:
            first_rl = 1 if _is_rate_limit_error(exc) else 0
            fallback = (os.getenv("FALLBACK_PROVIDER") or "").strip().lower()
            if fallback in SUPPORTED_PROVIDERS and fallback != self.provider and _has_key(fallback):
                fb_client = LLMClient(provider=fallback)
                reply, tokens, rl_hits = fb_client._chat_primary(
                    prompt, system_prompt=system_prompt
                )
                self.last_provider = fb_client.provider
                self.last_model = fb_client.model_name
                self.last_token_count = tokens
                self.last_rate_limit_hits = first_rl + rl_hits
                return reply
            self.last_rate_limit_hits = first_rl
            raise

    def _require_embeddings(self) -> GoogleGenerativeAIEmbeddings:
        if self.embeddings is None:
            raise RuntimeError(
                "Missing GEMINI_API_KEY (or GOOGLE_API_KEY) for embeddings. "
                "Groq has no embeddings endpoint and OpenRouter free embeddings are inconsistent."
            )
        return self.embeddings

    def embed(
        self,
        texts: list[str],
        batch_size: int = 25,
        task_type: str | None = "RETRIEVAL_DOCUMENT",
    ) -> list[list[float]]:
        if not texts:
            return []
        embeddings = self._require_embeddings()
        vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            batch_vectors = _retry_with_backoff(
                lambda b=batch: embeddings.embed_documents(
                    b,
                    batch_size=len(b),
                    task_type=task_type,
                )
            )
            vectors.extend(batch_vectors)
        return vectors

    def embed_query(
        self,
        text: str,
        task_type: str | None = "RETRIEVAL_QUERY",
    ) -> list[float]:
        embeddings = self._require_embeddings()
        return _retry_with_backoff(lambda: embeddings.embed_query(text, task_type=task_type))
