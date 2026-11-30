from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv() 


class LLMClient:
    def __init__(self):
        self.llm = init_chat_model("google_genai:gemini-2.5-flash")
        self.embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

    def chat(self, prompt: str) -> str:
        response = self.llm.invoke(prompt)
        return response.content

    def embed(self, text: str) -> list[float]:
        return self.embeddings.embed_query(text)