import ast
import json
import math
import operator
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq
from tavily import TavilyClient


load_dotenv(Path(__file__).resolve().with_name(".env"))
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

groq_api_key = os.getenv("GROQ_API_KEY")
tavily_api_key = os.getenv("TAVILY_API_KEY")

if not groq_api_key:
    raise RuntimeError("GROQ_API_KEY is missing from the environment or .env file.")
if not tavily_api_key:
    raise RuntimeError("TAVILY_API_KEY is missing from the environment or .env file.")

groq = Groq(api_key=groq_api_key)
tavily = TavilyClient(api_key=tavily_api_key)


def web_search(query: str) -> str:
    """Search the web for current information and return concise source details."""
    response = tavily.search(query=query, max_results=3, search_depth="basic")
    results = response.get("results", [])

    if not results:
        return f"No web search results were found for: {query}"

    return "\n\n".join(
        f"Title: {result.get('title', 'Untitled')}\n"
        f"URL: {result.get('url', '')}\n"
        f"Content: {result.get('content', '')}"
        for result in results
    )


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}


def _checked_number(value: int | float) -> int | float:
    if type(value) not in (int, float):
        raise ValueError("Only real numbers are supported.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("The result must be a finite number.")
    if isinstance(value, int) and value.bit_length() > 4096:
        raise ValueError("The result is too large.")
    return value


def _evaluate_expression(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _evaluate_expression(node.body)

    if isinstance(node, ast.Constant):
        return _checked_number(node.value)

    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _evaluate_expression(node.operand)
        return _checked_number(value if isinstance(node.op, ast.UAdd) else -value)

    if isinstance(node, ast.BinOp):
        operation = _BINARY_OPERATORS.get(type(node.op))
        if operation is None:
            raise ValueError("Only +, -, *, /, //, and % operations are supported.")
        left = _evaluate_expression(node.left)
        right = _evaluate_expression(node.right)
        return _checked_number(operation(left, right))

    raise ValueError("The expression contains an unsupported operation.")


def calculate(expression: str) -> str:
    """Safely evaluate a basic arithmetic expression."""
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Provide a non-empty arithmetic expression.")
    if len(expression) > 256:
        raise ValueError("The expression is too long.")

    parsed_expression = ast.parse(expression, mode="eval")
    return str(_evaluate_expression(parsed_expression))


AVAILABLE_TOOLS = {
    "web_search": web_search,
    "calculate": calculate,
}

tools = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the web for current information, news, recent events, "
                "prices, statistics, or facts that may have changed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "A specific and concise web search query.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": (
                "Calculate a basic arithmetic expression using +, -, *, /, //, or %."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "An arithmetic expression, such as '2500 * 0.15'.",
                    }
                },
                "required": ["expression"],
            },
        },
    },
]

SYSTEM_PROMPT = """\
You are a helpful assistant.

Use web_search for current or changing information.
Use calculate for arithmetic.
You may call tools multiple times. Once you have enough information, answer the user
clearly and include useful source URLs when you used web search.
"""


def run_agent(question: str, max_iterations: int = 5) -> str:
    """Answer a question, automatically calling tools when needed."""
    if max_iterations < 1:
        raise ValueError("max_iterations must be at least 1.")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    for _ in range(max_iterations):
        response = groq.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        message = response.choices[0].message
        messages.append(message)

        if not message.tool_calls:
            if not message.content:
                raise RuntimeError("The model returned an empty final answer.")
            return message.content

        for tool_call in message.tool_calls:
            tool_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)
            tool = AVAILABLE_TOOLS.get(tool_name)

            if tool is None:
                result = f"Unknown tool: {tool_name}"
            elif tool_name == "calculate":
                try:
                    result = tool(**arguments)
                except (ArithmeticError, SyntaxError, ValueError) as error:
                    result = f"Calculation error: {error}"
            else:
                result = tool(**arguments)

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                }
            )

    raise RuntimeError(
        f"The agent did not finish after {max_iterations} tool-calling rounds."
    )


if __name__ == "__main__":
    user_input = input("Ask me anything: ")
    print(run_agent(user_input))
