"""Offline smoke test for the RAG pipeline.

Runs without Elasticsearch or OpenAI: the Elasticsearch client and the LLM
client are replaced with fakes, while the retriever, prompt building and
RAGPipeline are the real project code. Documents come from the real dataset.

Run with: python -m pytest tests/
"""

import json
from pathlib import Path

from common.rag_helper import INSTRUCTIONS
from common.rag_pipeline import RAGPipeline
from intro.search import ElasticRetriever

DATA_PATH = Path(__file__).resolve().parents[1] / "intro" / "data" / "documents.json"


class FakeElasticsearch:
    def __init__(self, documents):
        self.documents = documents
        self.requests = []

    def search(self, index, body):
        self.requests.append({"index": index, "body": body})
        size = body["size"]
        course = body["query"]["bool"]["filter"]["term"]["course"]
        hits = [d for d in self.documents if d["course"] == course][:size]
        return {"hits": {"hits": [{"_score": 1.0, "_source": d} for d in hits]}}


class FakeLLMClient:
    """Mimics client.chat.completions.create(...) and records the call."""

    def __init__(self, answer):
        self.answer = answer
        self.calls = []
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        message = type("Message", (), {"content": self.answer})()
        choice = type("Choice", (), {"message": message})()
        return type("Response", (), {"choices": [choice]})()


def test_rag_pipeline_passes_retrieved_context_to_llm():
    documents = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    retriever = ElasticRetriever()
    retriever.es_client = FakeElasticsearch(documents)
    llm = FakeLLMClient(answer="Yes, you can still join.")

    rag = RAGPipeline(
        retriever=retriever,
        llm_client=llm,
        model_name="fake-model",
        instructions=INSTRUCTIONS,
        course_type="llm-zoomcamp",
        top_n=2,
    )

    question = "Can I still join the course?"

    # Retrieval returns documents in the expected format.
    retrieved = retriever.search(question, course_type="llm-zoomcamp", top_n=2)
    assert len(retrieved) == 2
    for doc in retrieved:
        assert set(doc) == {"id", "course", "section", "question", "answer"}
        assert doc["course"] == "llm-zoomcamp"

    answer = rag.ask(question)

    # The answer is returned to the caller unchanged.
    assert answer == "Yes, you can still join."

    # The retriever got the pipeline's settings.
    request = retriever.es_client.requests[-1]
    assert request["index"] == "course-faq"
    assert request["body"]["size"] == 2

    # The model received the instructions, the question and the retrieved context.
    assert len(llm.calls) == 1
    call = llm.calls[0]
    assert call["model"] == "fake-model"
    system_message, user_message = call["messages"]
    assert system_message == {"role": "system", "content": INSTRUCTIONS}
    assert user_message["role"] == "user"
    prompt = user_message["content"]
    assert "CONTEXT:" in prompt and "QUESTION:" in prompt
    assert question in prompt
    for doc in retrieved:
        assert f"Question: {doc['question']}" in prompt
        assert f"Answer: {doc['answer']}" in prompt
