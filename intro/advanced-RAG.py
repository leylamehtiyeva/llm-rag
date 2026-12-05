import os

from openai import OpenAI

from common.config import MODEL_NAME
from common.rag_helper import INSTRUCTIONS
from common.rag_pipeline import RAGPipeline
from intro.search import ElasticRetriever

QUESTION = "hey,can i still join the course?"


def main() -> None:
    # Uses OpenAI by default. Set OLLAMA_BASE_URL / OLLAMA_API_KEY
    # to point the same client at a local Ollama endpoint.
    client = OpenAI(
        base_url=os.getenv("OLLAMA_BASE_URL"),
        api_key=os.getenv("OLLAMA_API_KEY"),
    )

    retriever = ElasticRetriever()

    rag = RAGPipeline(
        retriever=retriever,
        llm_client=client,
        model_name=MODEL_NAME,
        instructions=INSTRUCTIONS,
    )

    answer = rag.ask(QUESTION)
    print(answer)


if __name__ == "__main__":
    main()
