import json
from typing import Any

from groq import Groq

from .tools import PROJECT_DIR, TOOLS, replace_code, search_files, search_lines


MAX_ATTEMPTS = 3
MAX_TOOL_ROUNDS_PER_ATTEMPT = 8
GROQ_MODEL = "openai/gpt-oss-120b"

SYSTEM_PROMPT = f"""\
You are a careful C++ debugging coding agent. The project directory is:
{PROJECT_DIR}

Understand the user's bug report; do not rely on fixed marker words. Use
search_files to find likely C++ files, search_lines to inspect the relevant code
and surrounding context, and replace_code only when you can provide the exact
old code and a safe replacement. Always inspect the file before editing. Do not
claim a change was made unless replace_code reports success. After a successful
replacement, confirm the result in your final response.
"""


def _call_tool(tool_call: Any) -> str:
    name = tool_call.function.name
    print(f"[TOOL] {name} called")

    try:
        arguments = json.loads(tool_call.function.arguments)
    except (json.JSONDecodeError, TypeError) as error:
        return f"Error: Invalid JSON tool arguments: {error}"

    if not isinstance(arguments, dict):
        return "Error: Tool arguments must be a JSON object."

    tools = {
        "search_files": search_files,
        "search_lines": search_lines,
        "replace_code": replace_code,
    }
    tool = tools.get(name)
    if tool is None:
        return f"Error: Unknown tool '{name}'."

    try:
        return tool(**arguments)
    except (TypeError, ValueError) as error:
        return f"Error: Invalid arguments for {name}: {error}"


def ask_llm_to_fix_bug(bug_description: str, groq: Groq) -> bool:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Bug report: {bug_description}"},
    ]
    replacement_made = False

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\n[LLM] Attempt {attempt}/{MAX_ATTEMPTS}")
        if attempt == 1:
            print("[LLM] Understanding bug description...")

        for _ in range(MAX_TOOL_ROUNDS_PER_ATTEMPT):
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
                answer = (getattr(message, "content", None) or "").strip()
                if answer:
                    print(f"[LLM] {answer}")
                if replacement_made:
                    print("[LLM] Bug fix completed successfully.")
                    return True

                if attempt < MAX_ATTEMPTS:
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "The bug has not been fixed yet. Continue investigating "
                                "using the available tools, or explain what information "
                                "you still need."
                            ),
                        }
                    )
                break

            for tool_call in tool_calls:
                result = _call_tool(tool_call)
                print(f"[TOOL RESULT] {result}")
                if (
                    tool_call.function.name == "replace_code"
                    and result.startswith("Code successfully replaced")
                ):
                    replacement_made = True
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result,
                    }
                )
        else:
            if attempt < MAX_ATTEMPTS:
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Continue from the tool results above. Try a different "
                            "approach if the current one did not identify or fix the bug."
                        ),
                    }
                )

    print("The agent could not solve the bug within 3 attempts.")
    return False
