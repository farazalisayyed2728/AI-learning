from typing import TypedDict
from groq import Groq
from dotenv import load_dotenv
import os
from pathlib import Path
import json

from time import time

# Customer-wise invalid attempts
invalid_attempts = {}

# Customer-wise blocked time
blocked_until = {}

MAX_ATTEMPTS = 3
BLOCK_DURATION = 10 * 60  # 10 minutes

# =========================
# ENVIRONMENT SETUP
# =========================

load_dotenv(Path(__file__).resolve().with_name(".env"))
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

groq_api_key = os.getenv("GROQ_API_KEY")


# =========================
# LANGGRAPH STATE
# =========================

class State(TypedDict):
    number: int


# =========================
# RESTAURANT MENU
# =========================

menu = {
    1: {
        "Dish": "Biryani",
        "Price": 500,
        "remain_Quantity": 4
    },
    2: {
        "Dish": "Pizza",
        "Price": 350,
        "remain_Quantity": 10
    },
    3: {
        "Dish": "Burger",
        "Price": 150,
        "remain_Quantity": 15
    },
    4: {
        "Dish": "Paneer Tikka",
        "Price": 250,
        "remain_Quantity": 8
    },
    5: {
        "Dish": "Cold Coffee",
        "Price": 120,
        "remain_Quantity": 12
    }
}


# =========================
# RESTAURANT FUNCTIONS
# =========================

def get_menu():
    """Return the restaurant menu."""

    return menu


def take_order(
    customer_id: str = "guest",
    dish_number: int = None,
    quantity: int = 1,
    dish_name: str = None
):
    """Place a restaurant order and update stock."""

    # Check if customer is blocked
    current_time = time()

    if customer_id in blocked_until:

        if current_time < blocked_until[customer_id]:

            remaining_time = int(
                blocked_until[customer_id] - current_time
            )

            minutes = remaining_time // 60
            seconds = remaining_time % 60

            return {
                "status": "blocked",
                "message": (
                    f"You are blocked. Try again after "
                    f"{minutes} minutes and {seconds} seconds."
                )
            }

        # Block expired
        del blocked_until[customer_id]
        invalid_attempts[customer_id] = 0

    # Find dish using dish number or dish name
    dish = None

    if dish_number is not None:

        dish = menu.get(dish_number)

    elif dish_name is not None:

        for item in menu.values():

            if item["Dish"].lower() == dish_name.lower():
                dish = item
                break

    # Invalid dish handling
    if dish is None:

        return check_invalid_order(
            customer_id,
            dish_name or str(dish_number)
        )

    # Validate quantity
    if quantity <= 0:
        return {
            "status": "error",
            "message": "Quantity must be greater than zero."
        }

    # Check stock
    if quantity > dish["remain_Quantity"]:

        return {
            "status": "error",
            "message": (
                f"Only {dish['remain_Quantity']} "
                f"{dish['Dish']} available."
            )
        }

    # Update stock
    dish["remain_Quantity"] -= quantity

    total_price = dish["Price"] * quantity

    return {
        "status": "success",
        "Dish": dish["Dish"],
        "Price": dish["Price"],
        "Quantity": quantity,
        "Total": total_price,
        "Remaining_Quantity": dish["remain_Quantity"]
    }


def calculate_bill(dish_number: int, quantity: int):
    """Calculate the total bill for a menu item."""

    if dish_number not in menu:
        return "Invalid dish number."

    if quantity <= 0:
        return "Quantity must be greater than zero."

    dish = menu[dish_number]

    total = dish["Price"] * quantity

    return {
        "Dish": dish["Dish"],
        "Price": dish["Price"],
        "Quantity": quantity,
        "Total_Bill": total
    }



def check_invalid_order(customer_id: str, dish_name: str):

    current_time = time()

    # Check if customer is currently blocked
    if customer_id in blocked_until:

        if current_time < blocked_until[customer_id]:

            remaining_time = int(
                blocked_until[customer_id] - current_time
            )

            remaining_minutes = remaining_time // 60
            remaining_seconds = remaining_time % 60

            return {
                "status": "blocked",
                "message": (
                    f"Invalid orders are blocked. "
                    f"Try again after {remaining_minutes} minutes "
                    f"and {remaining_seconds} seconds."
                )
            }

        else:
            # Block expired
            del blocked_until[customer_id]
            invalid_attempts[customer_id] = 0

    # Increase invalid attempt count
    invalid_attempts[customer_id] = (
        invalid_attempts.get(customer_id, 0) + 1
    )

    attempts = invalid_attempts[customer_id]

    # Block after 3 invalid attempts
    if attempts >= MAX_ATTEMPTS:

        blocked_until[customer_id] = (
            current_time + BLOCK_DURATION
        )

        return {
            "status": "blocked",
            "message": (
                "You have made 3 invalid order attempts. "
                "Invalid orders are blocked for 10 minutes."
            )
        }

    remaining_attempts = MAX_ATTEMPTS - attempts

    return {
        "status": "invalid",
        "message": (
            f"'{dish_name}' is not available on our menu. "
            f"You have {remaining_attempts} attempts remaining."
        )
    }


# =========================
# AVAILABLE TOOLS
# =========================

AVAILABLE_TOOLS = {
    "get_menu": get_menu,
    "take_order": take_order,
    "calculate_bill": calculate_bill,
}


# =========================
# GROQ TOOL DEFINITIONS
# =========================

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_menu",
            "description": (
                "Get the restaurant menu with dish names, prices, "
                "and available quantities."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "take_order",
            "description": (
                "Place a customer order by selecting a dish number "
                "and specifying the quantity. Check availability "
                "and update the remaining stock."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "dish_number": {
                        "type": "integer",
                        "description": "Menu item number from 1 to 5."
                    },
                    "quantity": {
                        "type": "integer",
                        "description": (
                            "Number of dishes the customer wants to order."
                        )
                    }
                },
                "required": [
                    "dish_number",
                    "quantity"
                ]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "calculate_bill",
            "description": (
                "Calculate the total bill for a dish using its price "
                "and the requested quantity."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "dish_number": {
                        "type": "integer",
                        "description": "Menu item number from 1 to 5."
                    },
                    "quantity": {
                        "type": "integer",
                        "description": "Quantity of the dish."
                    }
                },
                "required": [
                    "dish_number",
                    "quantity"
                ]
            }
        }
    }
]


# =========================
# TEST RESTAURANT FUNCTIONS
# =========================

if __name__ == "__main__":

    print("Welcome to our Restaurant!")
    print("-" * 35)

    for number, item in menu.items():
        print(
            f"{number}. {item['Dish']} - "
            f"₹{item['Price']} "
            f"(Available: {item['remain_Quantity']})"
        )

    print("-" * 35)

    # Example: Order 2 Biryani
    order_result = take_order(
        dish_number=1,
        quantity=2
    )

    print("\nOrder Result:")
    print(order_result)

    # Example: Calculate bill for 2 Biryani
    bill_result = calculate_bill(
        dish_number=1,
        quantity=2
    )

    print("\nBill:")
    print(bill_result)