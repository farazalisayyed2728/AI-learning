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

The eval sends live test cases to Groq and reports tool routing,
unexpected order information, prompt-injection behavior, and edge cases:

```bash
uv run eval.py
```

## Observability

Each agent request appends a JSON record to `order_agent_traces.jsonl`. Records
include a trace ID, UTC timestamps, user input, token counts and latency for
each LLM call, estimated LLM cost, tool arguments/results/latency, final answer,
and request totals. The local trace file is git-ignored.

Cost estimates use Groq's published [GPT-OSS-120B rates](https://console.groq.com/docs/models)
($0.33 per million input tokens and $0.71 per million output tokens). Override these rates with
`GROQ_INPUT_COST_PER_MILLION_USD` and `GROQ_OUTPUT_COST_PER_MILLION_USD` if your
account's pricing differs. Set `ORDER_AGENT_TRACE_FILE` to change the log path.