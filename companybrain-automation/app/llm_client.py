import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.messages import SystemMessage, HumanMessage

load_dotenv()


class LLMClient:
    def __init__(self):
        self.provider = os.getenv("PROVIDER", "gemini").lower()

        if self.provider == "gemini":
            self.llm = init_chat_model("google_genai:gemini-2.5-flash")
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        self.embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

    def chat(self, prompt: str, system_prompt: str | None = None) -> str:
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))

        response = self.llm.invoke(messages)
        return response.content

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.embeddings.embed_documents(texts)