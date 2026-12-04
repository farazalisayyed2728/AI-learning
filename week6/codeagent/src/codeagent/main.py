import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from .agent import ask_llm_to_fix_bug


PROJECT_DIR = Path(__file__).resolve().parents[2]
SOURCE_FILE = PROJECT_DIR / "main.cpp"
load_dotenv(PROJECT_DIR / ".env")
load_dotenv(PROJECT_DIR.parent.parent / ".env")


def main() -> None:
    print("Groq C++ Coding Agent")
    print(f"Source file: {SOURCE_FILE}")

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing from the workspace .env file.")

    groq = Groq(api_key=api_key)
    try:
        bug_description = input("\nDescribe the bug: ").strip()
    except EOFError:
        print("\nInput ended before a bug description was entered.")
        print("Run this command directly in an interactive terminal:")
        print("  uv run codeagent")
        return

    if not bug_description:
        print("No bug description was provided.")
        return

    ask_llm_to_fix_bug(bug_description, groq)
