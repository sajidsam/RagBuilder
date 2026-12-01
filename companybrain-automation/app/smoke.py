from app.llm_client import LLMClient


def main():
    client = LLMClient()
    reply = client.chat("Say hello in one word.")
    print("Chat response:", reply)

    vectors = client.embed(["Test document chunk"])
    print("Embedding vector length:", len(vectors[0]))


if __name__ == "__main__":
    main()