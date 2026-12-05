from openai import OpenAI

from common.config import MODEL_NAME, OPENAI_API_KEY
from common.rag_helper import INSTRUCTIONS
from common.rag_pipeline import RAGPipeline
from vector_search_app.elastic_search_knn import ElasticVectorRetriever

QUESTION = "Hi, guys!I have a question. I have already ended the course and want to start doing the capstone project.Is is okey if I’ll join the live cohort and I’ll check 3 homework assignments, but I won’t do any of my own. Will that be enough?"


def main() -> None:
    client = OpenAI(
        api_key=OPENAI_API_KEY,
    )

    retriever = ElasticVectorRetriever()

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
