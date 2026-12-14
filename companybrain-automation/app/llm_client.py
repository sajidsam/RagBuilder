import os
from pathlib import Path
import random
import time

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import GoogleGenerativeAIEmbeddings

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_EMBEDDING_MODEL = "models/gemini-embedding-001"


def _is_rate_limit_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return "429" in text or "resource_exhausted" in text or "rate limit" in text


def _retry_with_backoff(fn, max_attempts: int = 5, base_delay: float = 1.5):
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            if attempt == max_attempts - 1 or not _is_rate_limit_error(exc):
                raise
            delay = base_delay * (2 ** attempt) + random.uniform(0.0, 0.75)
            time.sleep(delay)


class LLMClient:
    def __init__(self):
        self.provider = os.getenv("PROVIDER", "gemini").strip().lower()

        if self.provider != "gemini":
            raise ValueError(f"Unsupported provider: {self.provider}")

        if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
            raise RuntimeError(
                f"Missing GEMINI_API_KEY (or GOOGLE_API_KEY). Checked {ENV_PATH}"
            )

        self.model_name = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
        self.embedding_model = os.getenv(
            "GEMINI_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL
        ).strip()

        self.llm = init_chat_model(
            f"google_genai:{self.model_name}",
            timeout=30,
            max_retries=2,
        )
        self.embeddings = GoogleGenerativeAIEmbeddings(model=self.embedding_model)

    def chat(self, prompt: str, system_prompt: str | None = None) -> str:
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))

        response = _retry_with_backoff(lambda: self.llm.invoke(messages))
        if getattr(response, "text", None):
            return response.text
        if isinstance(response.content, str):
            return response.content
        return str(response.content)

    def embed(
        self,
        texts: list[str],
        batch_size: int = 25,
        task_type: str | None = "RETRIEVAL_DOCUMENT",
    ) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            batch_vectors = _retry_with_backoff(
                lambda b=batch: self.embeddings.embed_documents(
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
        return _retry_with_backoff(
            lambda: self.embeddings.embed_query(text, task_type=task_type)
        )
