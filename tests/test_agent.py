"""Offline tests for the tool-calling loop in agents/my_agents.py.

The OpenAI client and the retriever are fakes; responses are built from the
real Responses API types so the loop sees the same objects as in production.
"""

import json

from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

from agents.my_agents import SEARCH_TOOL, agent_loop


def function_call(name, arguments, call_id="call_1"):
    return ResponseFunctionToolCall(
        type="function_call", name=name, arguments=arguments, call_id=call_id
    )


def message(text):
    return ResponseOutputMessage(
        id="msg_1",
        type="message",
        role="assistant",
        status="completed",
        content=[ResponseOutputText(type="output_text", text=text, annotations=[])],
    )


class FakeResponse:
    def __init__(self, output):
        self.output = output


class FakeOpenAI:
    """Returns the scripted outputs in order and records every request."""

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.requests = []
        self.responses = self

    def create(self, **kwargs):
        # Copy the input list: the loop keeps appending to the same list.
        self.requests.append({**kwargs, "input": list(kwargs["input"])})
        return FakeResponse(self.outputs.pop(0))


class FakeRetriever:
    def __init__(self):
        self.queries = []

    def search(self, query):
        self.queries.append(query)
        return [{"id": "doc1", "question": "Can I still join?", "answer": "Yes."}]


def run(client, retriever, max_iter=5):
    return agent_loop(
        question="Can I still join the course?",
        client=client,
        retriever=retriever,
        model_name="fake-model",
        max_iter=max_iter,
    )


def test_search_call_is_executed_and_result_sent_back():
    client = FakeOpenAI([
        [function_call("search", json.dumps({"query": "join course late"}))],
        [message("Yes, you can still join.")],
    ])
    retriever = FakeRetriever()

    answer = run(client, retriever)

    assert answer == "Yes, you can still join."
    assert retriever.queries == ["join course late"]
    assert len(client.requests) == 2
    assert client.requests[0]["tools"] == [SEARCH_TOOL]

    second_input = client.requests[1]["input"]
    tool_output = second_input[-1]
    assert tool_output["type"] == "function_call_output"
    assert tool_output["call_id"] == "call_1"
    assert json.loads(tool_output["output"])[0]["id"] == "doc1"
    # The model's own function_call item precedes its output.
    assert second_input[-2].type == "function_call"


def test_direct_answer_without_tool_calls():
    client = FakeOpenAI([[message("Hello! Ask me about the course.")]])
    retriever = FakeRetriever()

    answer = run(client, retriever)

    assert answer == "Hello! Ask me about the course."
    assert retriever.queries == []
    assert len(client.requests) == 1


def test_unknown_tool_is_reported_to_the_model():
    client = FakeOpenAI([
        [function_call("delete_everything", "{}")],
        [message("Sorry, I could not do that.")],
    ])
    retriever = FakeRetriever()

    answer = run(client, retriever)

    assert answer == "Sorry, I could not do that."
    assert retriever.queries == []
    tool_output = client.requests[1]["input"][-1]
    assert "Unknown tool: delete_everything" in json.loads(tool_output["output"])["error"]


def test_stops_at_max_iterations():
    client = FakeOpenAI([
        [function_call("search", json.dumps({"query": f"q{i}"}), call_id=f"c{i}")]
        for i in range(10)
    ])
    retriever = FakeRetriever()

    answer = run(client, retriever, max_iter=3)

    assert answer is None
    assert len(client.requests) == 3
    assert retriever.queries == ["q0", "q1", "q2"]
