import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from groq import Groq


PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")
load_dotenv(PROJECT_DIR.parent / ".env")

GROQ_MODEL = "openai/gpt-oss-120b"


@dataclass
class AgentTrace:
    answer: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_results: list[str] = field(default_factory=list)

ORDER_HISTORY = [
    {
        "order_id": "A0001",
        "customer_name": "Aarav Sharma",
        "item": "Smartwatch",
        "price": 8999,
        "status": "Delivered",
    },
    {
        "order_id": "A0002",
        "customer_name": "Diya Patel",
        "item": "Laptop",
        "price": 54999,
        "status": "Out for delivery",
    },
    {
        "order_id": "A0003",
        "customer_name": "Rohan Mehta",
        "item": "Smartphone",
        "price": 29999,
        "status": "Placed",
    },
    {
        "order_id": "A0004",
        "customer_name": "Meera Iyer",
        "item": "Wireless Earbuds",
        "price": 4999,
        "status": "Shipped",
    },
    {
        "order_id": "A0005",
        "customer_name": "Kabir Khan",
        "item": "Tablet",
        "price": 18999,
        "status": "Processing",
    },
]

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_history",
            "description": (
                "Get electronic shop order history by customer name or order ID."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_name": {
                        "type": "string",
                        "description": "Customer name used to find their order.",
                    },
                    "order_id": {
                        "type": "string",
                        "description": "Order ID in A0001 to A0005 format.",
                    },
                },
                "additionalProperties": False,
            },
        },
    }
]

SYSTEM_PROMPT = """\
You are an electronic shop order assistant.
The user will provide only a customer name or an order ID.
Decide when get_order_history is needed and call it with the most appropriate
argument. If the user provides a customer name, pass customer_name.
If the user provides an order ID, pass order_id.
If the input looks like an order ID (letters followed by four digits),
such as A0002 or z9999, pass it as order_id even if the letters are lowercase.
After receiving the tool result, show the matching order history clearly.
Include the order ID, customer name, item, price, and status.
Do not invent orders or ask for unrelated information.
"""


def get_order_history(
    customer_name: str | None = None,
    order_id: str | None = None,
) -> str:
    name = customer_name.strip().lower() if customer_name else ""
    identifier = order_id.strip().upper() if order_id else ""

    matches = [
        order
        for order in ORDER_HISTORY
        if (name and order["customer_name"].lower() == name)
        or (identifier and order["order_id"].upper() == identifier)
    ]

    if not matches:
        return json.dumps(
            {"found": False, "message": "No order history found."},
            ensure_ascii=False,
        )

    return json.dumps(
        {"found": True, "orders": matches},
        ensure_ascii=False,
    )


def _call_tool(tool_call: Any) -> str:
    name = tool_call.function.name
    if name != "get_order_history":
        return f"Unknown tool: {name}"

    try:
        arguments = json.loads(tool_call.function.arguments)
    except (json.JSONDecodeError, TypeError) as error:
        return f"Invalid tool arguments: {error}"

    if not isinstance(arguments, dict):
        return "Tool arguments must be a JSON object."

    try:
        return get_order_history(**arguments)
    except (TypeError, ValueError) as error:
        return f"Invalid arguments for get_order_history: {error}"


def run_order_agent(user_input: str, groq: Groq) -> AgentTrace:
    trace = AgentTrace(answer="")
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_input},
    ]

    for _ in range(5):
        response = groq.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        message = response.choices[0].message
        messages.append(message)

        tool_calls = getattr(message, "tool_calls", None)
        if not tool_calls:
            trace.answer = (getattr(message, "content", None) or "").strip()
            return trace

        for tool_call in tool_calls:
            try:
                arguments = json.loads(tool_call.function.arguments)
            except (json.JSONDecodeError, TypeError):
                arguments = {}

            trace.tool_calls.append(
                {
                    "name": tool_call.function.name,
                    "arguments": arguments,
                }
            )
            result = _call_tool(tool_call)
            trace.tool_results.append(result)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                }
            )

    raise RuntimeError("The order agent did not finish after 5 attempts.")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print("Electronic Shop Order Agent")

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing from the week7/.env file.")

    groq = Groq(api_key=api_key)

    try:
        user_input = input("\nEnter your customer name or order ID: ").strip()
    except EOFError:
        print("\nInput ended before a customer name or order ID was entered.")
        print("Run this command directly in an interactive terminal:")
        print("  uv run week7")
        return

    if not user_input:
        print("No customer name or order ID was provided.")
        return

    trace = run_order_agent(user_input, groq)
    print(f"\n[LLM] {trace.answer}")


if __name__ == "__main__":
    main()
