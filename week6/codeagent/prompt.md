I want to build a simple AI coding agent in Python using the Groq LLM API.

Before starting, review my previous files and coding patterns so we can maintain consistency with my existing learning approach.

1. Project Goal

Build a coding agent that can identify and fix simple bugs in a C++ file based on bug descriptions provided in simple English through the CLI.

Do not use LangGraph. Keep the implementation simple and easy to understand.

2. Agent Tools

The LLM should have access to the following tools:

Search Files Tool: Searches the project and returns file paths that may be relevant to the reported bug.

Search Lines Tool: Searches inside a specific file and returns relevant code lines along with their line numbers.

Replace Code Tool: Replaces the incorrect code at the specified line or location with the corrected code.

The LLM should decide which tools to call and when to use them.

3. Execution Flow

When I run the Python agent, it should ask me to describe the bug in simple English.

The LLM should understand the bug description.

It should search for relevant files using its tools.

It should inspect relevant code and identify the problematic lines.

It should determine the required correction and use the replacement tool.

It should repeat the process if the bug is not resolved.

Print clear messages whenever the LLM calls a tool, including the tool name and its purpose, so I can understand the complete execution flow.

4. Retry Limit

Maximum attempts: 3.

If the agent cannot solve the bug within 3 attempts, it should stop and print a clear message saying that it could not solve the bug.

It must not enter an infinite loop.

5. Initial C++ File

Prepare a simple C++ boilerplate file containing basic code.

Important:

Do not introduce any bugs initially.

Do not write any test cases.

I will manually introduce bugs into the C++ file to test the agent.

6. Implementation Requirements

Use Python and Groq LLM.

Do not use LangGraph.

Keep the code modular and beginner-friendly.

Clearly separate the agent logic and tool implementations.

The agent should automatically work with the modified C++ file when I run it again.

Do not introduce unnecessary complexity.

The goal is to understand how an LLM-based coding agent uses tools to inspect files, identify bugs, and modify code autonomously.