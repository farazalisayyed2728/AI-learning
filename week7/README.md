## Electronic Shop Order Agent

This Week 7 project is a simple Groq-powered agent with one tool,
`get_order_history`. Enter a fake customer name or order ID and the LLM
decides whether to call the tool.

From the `week7` directory:

```bash
uv sync
uv run week7
```

Example inputs:

- `Aarav Sharma`
- `A0002`

## Run the eval

The eval sends five live test cases to Groq and reports tool routing,
unexpected order information, prompt-injection behavior, and edge cases:

```bash
uv run eval.py
```