Restaurant Management AI Agent
==============================

Run the mini-project:

```powershell
cd D:\AI_WITH_PRATYUSH\week4\miniproject
.\.venv\Scripts\python.exe Res_man_sys.py
```

The state machine extracts a dish and quantity, confirms stock, cooks, and serves
the order. `run_order()` accepts optional deterministic outcomes:

```python
from Res_man_sys import run_order

result = run_order(
    "I want 2 pizza",
    cook_results=[True],
    serve_results=[True],
)
print(result["status"], result["final_result"])
```

Order text extraction uses the Groq model `openai/gpt-oss-20b`. Set
`GROQ_API_KEY` in the project `.env` file.