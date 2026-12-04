import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from groq import Groq


PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
SOURCE_FILE = PROJECT_DIR / "main.cpp"
MAX_ATTEMPTS = 3
GROQ_MODEL = "openai/gpt-oss-120b"

load_dotenv(PROJECT_DIR.parent.parent / ".env")


def search_files(query: str) -> str:
    print(f"[TOOL] search_files called with query: {query!r}")
    matches: list[str] = []
    terms = [term.lower() for term in query.replace("(", " ").replace(")", " ").split() if len(term) > 2]

    for path in sorted(PROJECT_DIR.rglob("*")):
        if not path.is_file():
            continue
        if ".venv" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() not in {".cpp", ".cc", ".cxx", ".h", ".hpp"}:
            continue

        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue

        related_lines: list[str] = []
        for line_number, line in enumerate(lines, start=1):
            lower_line = line.lower()
            if any(term in lower_line for term in terms) or not terms:
                related_lines.append(f"{line_number}: {line}")

        if related_lines:
            relative_path = path.relative_to(PROJECT_DIR).as_posix()
            matches.append(
                f"{relative_path}\n"
                + "\n".join(f"  {entry}" for entry in related_lines)
            )

    return "\n\n".join(matches) if matches else "No related C++ lines found."


def replace_line(file: str, line_number: int, old_line: str, new_line: str) -> str:
    print(
        "[TOOL] replace_line called "
        f"for {file!r}, line {line_number}"
    )

    target = (PROJECT_DIR / file).resolve()
    try:
        target.relative_to(PROJECT_DIR.resolve())
    except ValueError:
        return f"Error: File is outside the project: {file}"

    if not target.is_file():
        return f"Error: File does not exist: {file}"

    lines = target.read_text(encoding="utf-8").splitlines()
    if line_number < 1 or line_number > len(lines):
        return f"Error: Line number {line_number} is outside 1-{len(lines)}."

    current_line = lines[line_number - 1]
    if old_line not in current_line:
        return (
            f"Error: old_line was not found on line {line_number}. "
            f"Current line: {current_line!r}"
        )

    lines[line_number - 1] = current_line.replace(old_line, new_line, 1)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f"Successfully replaced line {line_number} in {file}."


SEARCH_FILES_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search C++ project files and return paths and matching line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural-language or code keywords related to the bug.",
                    }
                },
                "required": ["query"],
            },
        },
    }
]

REPLACE_LINE_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "replace_line",
            "description": "Replace a matching line in a C++ source file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file": {"type": "string"},
                    "line_number": {"type": "integer"},
                    "old_line": {"type": "string"},
                    "new_line": {"type": "string"},
                },
                "required": ["file", "line_number", "old_line", "new_line"],
            },
        },
    }
]

ALL_TOOLS = SEARCH_FILES_TOOL + REPLACE_LINE_TOOL


def ask_llm_to_fix_bug(bug_description: str, groq: Groq) -> bool:
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "You are a careful C++ debugging coding agent. "
                "Use search_files first to locate relevant code and line numbers. "
                "Use replace_line to apply a complete fix. "
                "Always preserve the rest of the file. "
                "After the fix, confirm it briefly. "
                "If you cannot identify a safe fix, say that you cannot solve it."
            ),
        },
        {
            "role": "user",
            "content": (
                f"The C++ project is at {PROJECT_DIR}. "
                f"Bug report: {bug_description}"
            ),
        },
    ]

    did_replace = False

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\n[LLM] Attempt {attempt}/{MAX_ATTEMPTS}")
        response = groq.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            tools=ALL_TOOLS,
            tool_choice="auto",
        )
        message = response.choices[0].message
        messages.append(message)

        tool_calls = getattr(message, "tool_calls", None)
        if not tool_calls:
            content = getattr(message, "content", None) or ""
            print(f"[LLM] {content.strip()}")
            if did_replace:
                return True
            return False

        for tool_call in tool_calls:
            name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)

            if name == "search_files":
                result = search_files(**arguments)
            elif name == "replace_line":
                result = replace_line(**arguments)
                if result.startswith("Successfully"):
                    did_replace = True
            else:
                result = f"Unknown tool: {name}"

            print(f"[TOOL RESULT] {result}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result),
                }
            )

    print(
        "\nThe agent could not solve the bug within "
        f"{MAX_ATTEMPTS} attempts."
    )
    return False


def main() -> None:
    print("C++ Coding Agent")
    print(f"Source file: {SOURCE_FILE}")

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing from the workspace .env file.")

    groq = Groq(api_key=api_key)
    bug_description = input("\nDescribe the bug: ").strip()
    if not bug_description:
        print("No bug description was provided.")
        return

    solved = ask_llm_to_fix_bug(bug_description, groq)
    if solved:
        print("\nBug fix applied successfully.")
