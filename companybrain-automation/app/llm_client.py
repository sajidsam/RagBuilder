import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import GoogleGenerativeAIEmbeddings

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_EMBEDDING_MODEL = "models/gemini-embedding-001"


class LLMClient:
    """Wrapper around LangChain chat and embedding models."""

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

        response = self.llm.invoke(messages)
        if getattr(response, "text", None):
            return response.text
        if isinstance(response.content, str):
            return response.content
        return str(response.content)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.embeddings.embed_documents(texts)
