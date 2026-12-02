import ast
import json
import math
import operator
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from groq import Groq
from tavily import TavilyClient


PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")
load_dotenv(PROJECT_DIR.parent.parent / ".env")

GROQ_MODEL = "openai/gpt-oss-120b"
MAX_ATTEMPTS = 5
NOTES_FILE = PROJECT_DIR / "agent_notes.txt"

groq_api_key = os.getenv("GROQ_API_KEY")
tavily_api_key = os.getenv("TAVILY_API_KEY")

if not groq_api_key:
    raise RuntimeError("GROQ_API_KEY is missing from the environment or .env file.")
if not tavily_api_key:
    raise RuntimeError("TAVILY_API_KEY is missing from the environment or .env file.")

groq = Groq(api_key=groq_api_key)
tavily = TavilyClient(api_key=tavily_api_key)


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    api_calls: int = 0

    def add(self, response) -> None:
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        self.prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
        self.completion_tokens += getattr(usage, "completion_tokens", 0) or 0
        self.total_tokens += getattr(usage, "total_tokens", 0) or 0
        self.api_calls += 1

    def as_dict(self) -> dict:
        return {
            "api_calls": self.api_calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass
class AgentResult:
    answer: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    details: dict = field(default_factory=dict)


def web_search(query: str) -> str:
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
    ast.Pow: operator.pow,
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
            raise ValueError("Unsupported arithmetic operation.")
        left = _evaluate_expression(node.left)
        right = _evaluate_expression(node.right)
        if isinstance(node.op, ast.Pow) and abs(left) ** abs(right) > 10**100:
            raise ValueError("The result is too large.")
        return _checked_number(operation(left, right))
    raise ValueError("The expression contains an unsupported operation.")


def calculate(expression: str) -> str:
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Provide a non-empty arithmetic expression.")
    if len(expression) > 256:
        raise ValueError("The expression is too long.")
    parsed = ast.parse(expression, mode="eval")
    return str(_evaluate_expression(parsed))


SEARCH_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web for current facts, prices, statistics, news, or sources.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    }
]

MATH_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "Safely evaluate a Python-style arithmetic expression.",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
            },
        },
    }
]


def ask_llm(
    system_prompt: str,
    user_prompt: str,
    tools: list | None = None,
    usage: TokenUsage | None = None,
    max_attempts: int = MAX_ATTEMPTS,
    response_format: dict | None = None,
) -> tuple[str, list[dict] | None]:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    for _ in range(max_attempts):
        kwargs = {"model": GROQ_MODEL, "messages": messages}
        if tools:
            kwargs.update({"tools": tools, "tool_choice": "auto"})
        if response_format:
            kwargs["response_format"] = response_format
        response = groq.chat.completions.create(**kwargs)
        if usage:
            usage.add(response)

        message = response.choices[0].message
        messages.append(message)

        if not getattr(message, "tool_calls", None):
            content = getattr(message, "content", None)
            if not content:
                content = getattr(message, "reasoning", None)
            if not content:
                finish_reason = getattr(response.choices[0], "finish_reason", "unknown")
                raise RuntimeError(
                    "The LLM returned an empty response "
                    f"(finish_reason={finish_reason}). "
                    "The model may have stopped without visible content."
                )
            return content, None

        tool_results = []
        for tool_call in message.tool_calls:
            name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)
            if name == "web_search":
                result = web_search(**arguments)
            elif name == "calculate":
                try:
                    result = calculate(**arguments)
                except (ArithmeticError, SyntaxError, ValueError) as error:
                    result = f"Calculation error: {error}"
            else:
                result = f"Unknown tool: {name}"

            tool_results.append({"name": name, "arguments": arguments, "result": result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result),
                }
            )

    raise RuntimeError(f"The LLM did not finish after {max_attempts} attempts.")


SINGLE_SYSTEM_PROMPT = """\
You are a helpful assistant with exactly two tools: web_search and calculate.
Use web_search for current or changing information. Use calculate for arithmetic.
Use tools when needed, possibly multiple times. Finish with a direct answer and
include useful URLs for web-search facts.
"""


def run_single_agent(question: str, max_attempts: int = MAX_ATTEMPTS) -> AgentResult:
    usage = TokenUsage()
    tools = SEARCH_TOOL + MATH_TOOL
    messages = [
        {"role": "system", "content": SINGLE_SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    for _ in range(max_attempts):
        response = groq.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        usage.add(response)
        message = response.choices[0].message
        messages.append(message)

        if not getattr(message, "tool_calls", None):
            if not message.content:
                raise RuntimeError("The single-agent model returned an empty answer.")
            return AgentResult(message.content, usage)

        for tool_call in message.tool_calls:
            name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)
            if name == "web_search":
                result = web_search(**arguments)
            elif name == "calculate":
                try:
                    result = calculate(**arguments)
                except (ArithmeticError, SyntaxError, ValueError) as error:
                    result = f"Calculation error: {error}"
            else:
                result = f"Unknown tool: {name}"
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result),
                }
            )

    raise RuntimeError(
        f"The single agent did not finish after {max_attempts} attempts."
    )


MANAGER_SYSTEM_PROMPT = """\
You manage two specialist helper LLMs:
- search: can use only web_search
- maths: can use only calculate

Read the original question and the notes. Either return JSON for one helper:
{"helper":"search","task":"specific search task"}
or {"helper":"maths","task":"specific arithmetic expression"}
or, when complete, {"helper":"final","answer":"clear final answer"}
Use up to five delegation rounds. Do not invent search facts or calculation results.
Any search or web-information work must be delegated to search.
Any arithmetic must be delegated to maths.
Do not answer search facts or calculations directly as final unless a helper result
has already been recorded in the notes.
"""

SEARCH_SYSTEM_PROMPT = """\
You are the search specialist. You may use only web_search.
Answer the search task concisely and include source titles and URLs.
"""

MATHS_SYSTEM_PROMPT = """\
You are the maths specialist. You may use only calculate.
Perform the requested arithmetic and report the exact result.
"""


def ask_manager_llm(
    question: str,
    notes: str,
    usage: TokenUsage,
) -> dict:
    content = ask_llm(
        MANAGER_SYSTEM_PROMPT,
        f"Original question:\n{question}\n\nNotes:\n{notes}",
        usage=usage,
    )[0]
    stripped = content.strip()

    try:
        decision = json.loads(stripped)
        if isinstance(decision, dict) and decision.get("helper"):
            return decision
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for index, character in enumerate(stripped):
        if character != "{":
            continue
        try:
            decision, _ = decoder.raw_decode(stripped[index:])
            if isinstance(decision, dict) and decision.get("helper"):
                return decision
        except json.JSONDecodeError:
            continue

    arithmetic_markers = ("+", "-", "*", "/", "%", "calculate", "how much", "cost")
    has_arithmetic = any(marker in question.lower() for marker in arithmetic_markers)
    search_markers = (
        "name",
        "river",
        "search",
        "current",
        "latest",
        "price",
        "fact",
        "india",
    )
    has_search_request = any(marker in question.lower() for marker in search_markers)

    if not notes and has_search_request:
        return {"helper": "search", "task": question}
    if not notes and has_arithmetic:
        return {"helper": "maths", "task": question}
    if notes and has_arithmetic:
        return {"helper": "maths", "task": question}
    if notes:
        return {
            "helper": "final",
            "answer": f"{notes.strip()}\n\n{stripped}".strip(),
        }

    return {"helper": "final", "answer": content}


def ask_search_llm(task: str, usage: TokenUsage) -> str:
    return ask_llm(
        SEARCH_SYSTEM_PROMPT,
        task,
        tools=SEARCH_TOOL,
        usage=usage,
    )[0]


def ask_maths_llm(task: str, usage: TokenUsage) -> str:
    return ask_llm(
        MATHS_SYSTEM_PROMPT,
        task,
        tools=MATH_TOOL,
        usage=usage,
    )[0]


def run_multi_agent(question: str, max_attempts: int = MAX_ATTEMPTS) -> AgentResult:
    usage = TokenUsage()
    NOTES_FILE.write_text("", encoding="utf-8")
    notes = ""

    for attempt in range(1, max_attempts + 1):
        decision = ask_manager_llm(question, notes, usage)
        helper = decision.get("helper")

        lower_question = question.lower()
        search_markers = (
            "river",
            "country",
            "name",
            "search",
            "current",
            "latest",
            "price",
            "fact",
            "india",
        )
        arithmetic_markers = ("+", "-", "*", "/", "%", "calculate", "how much", "cost")
        has_search_request = any(marker in lower_question for marker in search_markers)
        has_arithmetic = any(marker in lower_question for marker in arithmetic_markers)

        if helper == "final" and not notes and has_search_request:
            helper = "search"
            decision = {
                "helper": "search",
                "task": question,
            }
        elif helper == "final" and not notes and has_arithmetic:
            helper = "maths"
            decision = {
                "helper": "maths",
                "task": question,
            }
        elif helper == "final" and notes and has_arithmetic and "maths helper response" not in notes:
            helper = "maths"
            decision = {
                "helper": "maths",
                "task": question,
            }

        if helper == "final":
            answer = str(decision.get("answer", "")).strip()
            if not answer:
                raise RuntimeError("The manager returned an empty final answer.")
            NOTES_FILE.write_text(notes, encoding="utf-8")
            return AgentResult(answer, usage, {"rounds": attempt, "notes": notes})

        task = str(decision.get("task", "")).strip()
        if not task:
            task = question

        if helper == "search":
            result = ask_search_llm(task, usage)
            label = "search"
        elif helper == "maths":
            result = ask_maths_llm(task, usage)
            label = "maths"
        else:
            result = f"Unknown helper '{helper}'. Use search or maths."
            label = "manager"

        notes += f"{label} helper response: {result}\n"
        NOTES_FILE.write_text(notes, encoding="utf-8")

    raise RuntimeError(
        f"The manager did not finish after {max_attempts} delegation rounds."
    )


def compare_systems(question: str) -> dict:
    single = run_single_agent(question)
    multi = run_multi_agent(question)
    return {
        "question": question,
        "single_agent": {"answer": single.answer, "usage": single.usage.as_dict()},
        "multi_agent": {"answer": multi.answer, "usage": multi.usage.as_dict()},
        "token_comparison": {
            "single_total": single.usage.total_tokens,
            "multi_total": multi.usage.total_tokens,
            "used_more": (
                "single_agent"
                if single.usage.total_tokens > multi.usage.total_tokens
                else "multi_agent"
                if multi.usage.total_tokens > single.usage.total_tokens
                else "equal"
            ),
        },
    }


def print_comparison(comparison: dict) -> None:
    print("\nSINGLE-AGENT RESULT")
    print(comparison["single_agent"]["answer"])
    print("Usage:", comparison["single_agent"]["usage"])

    print("\nMULTI-AGENT RESULT")
    print(comparison["multi_agent"]["answer"])
    print("Usage:", comparison["multi_agent"]["usage"])

    print("\nTOKEN COMPARISON")
    print(json.dumps(comparison["token_comparison"], indent=2))


if __name__ == "__main__":
    print("Choose a mode:")
    print("1. Single-agent system")
    print("2. Multi-agent system")
    print("3. Compare both systems")
    choice = input("Choice: ").strip()

    question = input("Ask a question: ").strip()
    if not question:
        question = (
            "Search for the current price of gold per ounce and calculate "
            "the cost of 2.5 ounces, then subtract a 10% discount."
        )
        print("Using test question:", question)

    if choice == "1":
        print(run_single_agent(question).answer)
    elif choice == "2":
        print(run_multi_agent(question).answer)
    else:
        print_comparison(compare_systems(question))