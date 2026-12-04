# C++ Coding Agent

This coding agent uses Groq and three tools. The implementation is split into
beginner-friendly modules:

- `main.py`: CLI prompt and application entry point.
- `agent.py`: Groq conversation, tool calling, and the three-attempt loop.
- `tools.py`: `search_files`, `search_lines`, and `replace_code`.

`replace_code` only modifies a file when the exact old code appears exactly
once. `search_lines` includes surrounding context. Project-local `.env` is
loaded first; the repository-level `.env` is also checked as a fallback.

The agent starts with a bug-free C++ example in `main.cpp`. Add a bug to that
file, then run:

```powershell
cd D:\AI_WITH_PRATYUSH\week6\codeagent
uv run codeagent
```

Enter the bug in plain English at the prompt. The agent will print every tool
call and has a maximum of three attempts. You can also start it with:

```powershell
uv run python agent.py
```