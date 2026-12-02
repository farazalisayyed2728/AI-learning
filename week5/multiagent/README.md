## Single-agent and multi-agent Groq systems

This project provides two tool-using agent implementations:

- A single agent that can call Tavily web search and a safe Python-style calculator.
- A three-LLM multi-agent system with a manager, search specialist, and maths specialist.

Both systems stop after at most five attempts. Token usage is reported for every Groq API call.

### Run

```powershell
cd D:\AI_WITH_PRATYUSH\week5\multiagent
uv run main.py
```

Set `GROQ_API_KEY` and `TAVILY_API_KEY` in the project or workspace `.env` file.