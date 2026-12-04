# C++ Coding Agent

This coding agent uses Groq and three tools. The implementation is split into
three modules:

- `main.py`: CLI prompt and application entry point.
- `agent.py`: Groq conversation and the three-attempt loop.
- `tools.py`: `search_files`, `search_lines`, and `replace_code`.

The tools find C++ files that may be relevant to the bug, inspect relevant
lines with line numbers, and replace incorrect code on a specified line.

The agent starts with a bug-free C++ example in `main.cpp`. Add a bug to that
file, then run:

```powershell
cd D:\AI_WITH_PRATYUSH\week6\codeagent
uv run codeagent
```

Enter the bug in plain English at the prompt. The agent will print every tool
call and has a maximum of three attempts.