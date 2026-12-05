"""Tool-calling agent over the course FAQ (OpenAI Responses API + Elasticsearch).

The model decides when to call the `search` tool; each call runs a real
Elasticsearch BM25 search and the result is sent back to the model until it
produces a final answer or the iteration limit is reached.

Run from the repository root (requires Elasticsearch and an OpenAI API key):

    python -m agents.my_agents --question "Can I still join the course?"
"""

import argparse
import json

DEFAULT_QUESTION = "I just discovered the course, can I still join it?"

SEARCH_TOOL = {
    "type": "function",
    "name": "search",
    "description": "Search the FAQ database for entries matching the given query.",
    "parameters": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search query text to look up in the course FAQ.",
            }
        },
        "required": ["query"],
        "additionalProperties": False,
    },
}

ORCHESTRATOR_INSTRUCTIONS = """
You're a course teaching assistant.
You're given a question from a course student and your task is to answer it.

If you want to look up information, use the search function.
Use as many keywords from the user question as possible when making first requests.

Make multiple searches.

Try to expand your search by using new keywords
based on the results you get from the search.

At the end, ask if there are other areas that the user wants to explore.
""".strip()


def make_functional_call(functional_call, retriever) -> dict[str, str]:
    """Execute one function_call item and build its function_call_output."""
    if functional_call.name == "search":
        try:
            call_args = json.loads(functional_call.arguments)
            result = retriever.search(query=call_args["query"])
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            result = {"error": f"Invalid arguments for search: {error}"}
    else:
        # Reported back to the model instead of crashing the loop.
        result = {"error": f"Unknown tool: {functional_call.name}"}

    return {
        "type": "function_call_output",
        "call_id": functional_call.call_id,
        "output": json.dumps(result, ensure_ascii=False),
    }


def message_text(message) -> str:
    """Concatenate the text parts of an output message (skips refusals)."""
    return "".join(
        part.text for part in message.content if part.type == "output_text"
    )


def agent_loop(
    question: str,
    client,
    retriever,
    model_name: str,
    max_iter: int = 5,
) -> str | None:
    """Return the model's final answer, or None if max_iter is reached first."""
    messages = [
        {"role": "developer", "content": ORCHESTRATOR_INSTRUCTIONS},
        {"role": "user", "content": question},
    ]

    for i in range(1, max_iter + 1):
        print(f"Iteration #{i}")

        response = client.responses.create(
            model=model_name,
            input=messages,
            tools=[SEARCH_TOOL],
        )
        messages.extend(response.output)

        has_function_calls = False
        last_answer = None

        for item in response.output:
            if item.type == "function_call":
                print(f"  tool call: {item.name}({item.arguments})")
                messages.append(make_functional_call(item, retriever))
                has_function_calls = True
            elif item.type == "message":
                last_answer = message_text(item)
            # Other item types (e.g. reasoning) are kept in `messages` only.

        if not has_function_calls:
            return last_answer

    return None


def main() -> None:
    from openai import OpenAI

    from common.config import MODEL_NAME, OPENAI_API_KEY
    from intro.search import ElasticRetriever

    parser = argparse.ArgumentParser(description="Course FAQ tool-calling agent")
    parser.add_argument("--question", default=DEFAULT_QUESTION)
    parser.add_argument("--max-iter", type=int, default=5)
    args = parser.parse_args()

    answer = agent_loop(
        question=args.question,
        client=OpenAI(api_key=OPENAI_API_KEY),
        retriever=ElasticRetriever(),
        model_name=MODEL_NAME,
        max_iter=args.max_iter,
    )

    if answer is None:
        print(f"No final answer within {args.max_iter} iterations.")
    else:
        print(answer)


if __name__ == "__main__":
    main()
