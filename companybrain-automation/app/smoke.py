import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.llm_client import LLMClient


def main():
    client = LLMClient()
    print(f"Calling Gemini ({client.model_name})...", flush=True)

    reply = client.chat("Tell me about one top rated movie/series released this month ")
    print("Chat response:", reply)

    vectors = client.embed(["Test document chunk"])
    print("Embedding vector length:", len(vectors[0]))


if __name__ == "__main__":
    main()
