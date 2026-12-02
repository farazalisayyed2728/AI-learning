import random
import re
import json
import os
from pathlib import Path
from typing import Annotated, Callable, Literal, Optional, TypedDict

from dotenv import load_dotenv
from groq import APIError, Groq
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

load_dotenv(Path(__file__).resolve().with_name(".env"))
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

GROQ_MODEL = "openai/gpt-oss-20b"


menu = {
    1: {"Dish": "Biryani", "Price": 500, "remain_Quantity": 4},
    2: {"Dish": "Pizza", "Price": 350, "remain_Quantity": 10},
    3: {"Dish": "Burger", "Price": 150, "remain_Quantity": 15},
    4: {"Dish": "Paneer Tikka", "Price": 250, "remain_Quantity": 8},
    5: {"Dish": "Cold Coffee", "Price": 120, "remain_Quantity": 12},
}


class State(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    dish_name: Optional[str]
    required_quantity: int
    available_quantity: int
    status: str
    retry_attempts: int
    cook_retry_attempts: int
    serve_retry_attempts: int
    final_result: str
    user_decision: Optional[Literal["confirm_partial", "new_order", "cancel"]]


def get_menu():
    return menu


def extract_order(text: str) -> tuple[Optional[str], int]:
    api_key = os.getenv("GROQ_API_KEY")
    if api_key:
        try:
            client = Groq(api_key=api_key)
            menu_names = [item["Dish"] for item in menu.values()]
            response = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Extract one restaurant dish order from the user. "
                            f"Allowed dish names: {menu_names}. "
                            'Return JSON exactly like {"dish_name":"Pizza","quantity":2}. '
                            'If the text is unrelated or no dish is mentioned, '
                            'return {"dish_name":null,"quantity":0}. '
                            "Use an integer quantity; default to 1 only when a dish "
                            "is clearly mentioned and no quantity is given."
                        ),
                    },
                    {"role": "user", "content": text},
                ],
            )
            payload = json.loads(response.choices[0].message.content or "{}")
            raw_dish = payload.get("dish_name")
            raw_quantity = payload.get("quantity")
            dish_name = next(
                (
                    item["Dish"]
                    for item in menu.values()
                    if item["Dish"].lower() == str(raw_dish).lower()
                ),
                None,
            )
            try:
                quantity = int(raw_quantity) if raw_quantity is not None else 0
            except (TypeError, ValueError):
                quantity = 0
            return dish_name, max(quantity, 0)
        except (APIError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            pass

    lowered = text.lower()
    dish_name = None
    for item in menu.values():
        if item["Dish"].lower() in lowered:
            dish_name = item["Dish"]
            break

    quantity_match = re.search(r"\b(\d+)\b", text)
    quantity = int(quantity_match.group(1)) if quantity_match else 1
    return dish_name, max(quantity, 0)


def llm_order_node(state: State) -> dict:
    latest = state["messages"][-1].content if state.get("messages") else ""
    text = str(latest)
    dish_name, quantity = extract_order(text)

    if dish_name is None:
        retry_attempts = max(state.get("retry_attempts", 3) - 1, 0)
        message = (
            "I am a restaurant food-ordering assistant, not a general-purpose "
            "assistant. Please enter a dish from our menu and a quantity."
        )
        if retry_attempts == 0:
            message += " No order attempts remain."
            final_result = "NOT_COMPLETED"
            status = "ORDER_ATTEMPTS_EXHAUSTED"
        else:
            final_result = "PENDING"
            status = "WAITING_FOR_NEW_ORDER"
        return {
            "messages": [AIMessage(content=message)],
            "status": status,
            "retry_attempts": retry_attempts,
            "final_result": final_result,
        }

    return {
        "messages": [AIMessage(content=f"I understood: {quantity} x {dish_name}.")],
        "dish_name": dish_name,
        "required_quantity": quantity,
        "status": "EXTRACTED",
        "retry_attempts": state.get("retry_attempts", 3),
    }


def order_confirm_node(state: State) -> dict:
    dish_name = state.get("dish_name")
    required_quantity = state.get("required_quantity", 0)
    dish = next(
        (item for item in menu.values() if item["Dish"].lower() == str(dish_name).lower()),
        None,
    )

    available_quantity = int(dish["remain_Quantity"]) if dish else 0
    if dish is None or available_quantity == 0 or required_quantity <= 0:
        status = "NOT_AVAILABLE"
        message = f"Sorry, {dish_name or 'that dish'} is not available."
        final_result = "PENDING" if state.get("retry_attempts", 3) > 1 else "NOT_COMPLETED"
    elif required_quantity <= available_quantity:
        status = "CONFIRM"
        message = f"{dish_name} is fully available."
        final_result = "PENDING"
    else:
        status = "PARTIAL"
        message = (
            f"Only {available_quantity} x {dish_name} is available. "
            "Reply 'confirm partial' or 'new order'."
        )
        final_result = "PENDING"

    return {
        "available_quantity": available_quantity,
        "status": status,
        "final_result": final_result,
        "messages": [AIMessage(content=message)],
    }


def user_decision_node(state: State) -> dict:
    decision = state.get("user_decision")
    if decision == "confirm_partial":
        required_quantity = state["available_quantity"]
        return {
            "required_quantity": required_quantity,
            "status": "CONFIRM",
            "messages": [AIMessage(content=f"Confirmed: {required_quantity} x {state['dish_name']}.")],
        }

    remaining = max(state.get("retry_attempts", 3) - 1, 0)
    if remaining == 0:
        return {
            "status": "ORDER_ATTEMPTS_EXHAUSTED",
            "retry_attempts": 0,
            "final_result": "NOT_COMPLETED",
            "messages": [AIMessage(content="No order attempts remain. I am sorry.")],
        }
    return {
        "status": "WAITING_FOR_NEW_ORDER",
        "retry_attempts": remaining,
        "final_result": "PENDING",
        "messages": [AIMessage(content="Please place a new order.")],
    }


def route_after_confirm(state: State) -> str:
    if state["status"] == "CONFIRM":
        return "cook"
    if state["status"] in {"PARTIAL", "NOT_AVAILABLE"}:
        return "user_decision"
    return "end"


def route_after_llm(state: State) -> str:
    if state["status"] in {"WAITING_FOR_NEW_ORDER", "ORDER_ATTEMPTS_EXHAUSTED"}:
        return "end"
    return "order_confirm"


def route_after_user(state: State) -> str:
    if state["status"] == "CONFIRM":
        return "cook"
    return "end"


def build_graph(
    cook_random: Callable[[], float] = random.random,
    serve_random: Callable[[], float] = random.random,
):
    def cook_node(state: State) -> dict:
        succeeded = cook_random() >= 0.40
        if succeeded:
            return {
                "status": "READY",
                "messages": [AIMessage(content="Cooking completed.")],
            }

        remaining = max(state.get("cook_retry_attempts", 2) - 1, 0)
        if remaining == 0:
            return {
                "status": "COOK_FAILED",
                "cook_retry_attempts": 0,
                "final_result": "NOT_COMPLETED",
                "messages": [AIMessage(content="I am sorry. Cooking failed and no retry remains.")],
            }
        return {
            "status": "COOK_RETRY",
            "cook_retry_attempts": remaining,
            "messages": [AIMessage(content="Cooking failed. Retrying once.")],
        }

    def route_after_cook(state: State) -> str:
        if state["status"] == "READY":
            return "serve"
        if state["status"] == "COOK_RETRY":
            return "cook"
        return "end"

    def serve_node(state: State) -> dict:
        if serve_random() < 0.40:
            remaining = max(state.get("serve_retry_attempts", 2) - 1, 0)
            if remaining == 0:
                return {
                    "status": "SERVE_FAILED",
                    "serve_retry_attempts": 0,
                    "final_result": "NOT_COMPLETED",
                    "messages": [AIMessage(content="I am sorry. Serving failed and no retry remains.")],
                }
            return {
                "status": "COOK_RETRY_AFTER_SERVE",
                "serve_retry_attempts": remaining,
                "messages": [AIMessage(content="Serving failed. The cook will retry, then we will serve again.")],
            }

        dish_name = state.get("dish_name")
        quantity = state.get("required_quantity", 0)
        dish = next(
            (item for item in menu.values() if item["Dish"].lower() == str(dish_name).lower()),
            None,
        )
        if dish:
            dish["remain_Quantity"] = max(dish["remain_Quantity"] - quantity, 0)

        return {
            "status": "COMPLETE",
            "final_result": "COMPLETED",
            "messages": [AIMessage(content="Your order is complete.")],
        }

    def route_after_serve(state: State) -> str:
        if state["status"] == "COMPLETE":
            return "end"
        if state["status"] == "COOK_RETRY_AFTER_SERVE":
            return "cook"
        return "end"

    graph = StateGraph(State)
    graph.add_node("llm_order", llm_order_node)
    graph.add_node("order_confirm", order_confirm_node)
    graph.add_node("user_decision", user_decision_node)
    graph.add_node("cook", cook_node)
    graph.add_node("serve", serve_node)

    graph.add_edge(START, "llm_order")
    graph.add_conditional_edges(
        "llm_order",
        route_after_llm,
        {"order_confirm": "order_confirm", "end": END},
    )
    graph.add_conditional_edges(
        "order_confirm",
        route_after_confirm,
        {"cook": "cook", "user_decision": "user_decision", "end": END},
    )
    graph.add_conditional_edges(
        "user_decision",
        route_after_user,
        {"cook": "cook", "end": END},
    )
    graph.add_conditional_edges(
        "cook",
        route_after_cook,
        {"serve": "serve", "cook": "cook", "end": END},
    )
    graph.add_conditional_edges(
        "serve",
        route_after_serve,
        {"cook": "cook", "end": END},
    )
    return graph.compile()


def run_order(
    text: str,
    user_decision: Optional[Literal["confirm_partial", "new_order", "cancel"]] = None,
    cook_results: Optional[list[bool]] = None,
    serve_results: Optional[list[bool]] = None,
    initial_state: Optional[State] = None,
) -> dict:
    cook_values = iter([1.0 if success else 0.0 for success in (cook_results or [True])])
    serve_values = iter([1.0 if success else 0.0 for success in (serve_results or [True])])

    def cook_random():
        return next(cook_values, 1.0)

    def serve_random():
        return next(serve_values, 1.0)

    app = build_graph(cook_random=cook_random, serve_random=serve_random)
    state: State = dict(initial_state or {})
    state.update(
        {
            "messages": list(state.get("messages", [])) + [HumanMessage(content=text)],
            "status": "START" if initial_state is None else state.get("status", "START"),
            "retry_attempts": state.get("retry_attempts", 3),
            "cook_retry_attempts": state.get("cook_retry_attempts", 2),
            "serve_retry_attempts": state.get("serve_retry_attempts", 2),
            "final_result": state.get("final_result", "PENDING"),
            "user_decision": user_decision,
        }
    )
    return app.invoke(state)


def take_order(dish_name: str, quantity: int = 1) -> dict:
    return run_order(f"I want {quantity} {dish_name}")


def calculate_bill(dish_number: int, quantity: int):
    dish = menu.get(dish_number)
    if dish is None:
        return "Invalid dish number."
    if quantity <= 0:
        return "Quantity must be greater than zero."
    return {
        "Dish": dish["Dish"],
        "Price": dish["Price"],
        "Quantity": quantity,
        "Total_Bill": dish["Price"] * quantity,
    }


AVAILABLE_TOOLS = {
    "get_menu": get_menu,
    "take_order": take_order,
    "calculate_bill": calculate_bill,
}


if __name__ == "__main__":
    print("Welcome to the Restaurant AI Ordering System")
    print("Menu:")
    for number, item in menu.items():
        print(
            f"{number}. {item['Dish']} - "
            f"Rs. {item['Price']} (Available: {item['remain_Quantity']})"
        )

    print("\nType 'exit' to quit.")
    while True:
        text = input("You: ").strip()
        if text.lower() in {"exit", "quit"}:
            break

        result = run_order(text)
        print(f"Assistant: {result['messages'][-1].content}")
        if result["status"] in {"PARTIAL", "NOT_AVAILABLE"}:
            if result["status"] == "PARTIAL":
                choice = input("Choice (confirm partial/new order/cancel): ").strip().lower()
                decision = (
                    "confirm_partial"
                    if choice == "confirm partial"
                    else "new_order"
                    if choice == "new order"
                    else "cancel"
                )
                retry_result = run_order(text, user_decision=decision)
                print(f"Assistant: {retry_result['messages'][-1].content}")
