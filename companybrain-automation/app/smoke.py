import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.llm_client import LLMClient


def main():
    client = LLMClient()
    print(f"Calling {client.provider} ({client.model_name})...", flush=True)

    reply = client.chat("Reply with one short sentence confirming you are online.")
    print(f"Chat response ({client.last_provider}/{client.last_model}):", reply)

    if client.embeddings is not None:
        vectors = client.embed(["Test document chunk"])
        print("Embedding vector length:", len(vectors[0]))
    else:
        print("Embeddings skipped: GEMINI_API_KEY is not set.")


if __name__ == "__main__":
    main()
