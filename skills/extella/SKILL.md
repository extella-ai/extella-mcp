---
name: extella
description: Use when a task needs exact, repeatable results (reconciliation, calculations over files, tables or documents) and the Extella tools are connected. Finds a checked Extella program and runs it instead of writing the logic again.
---

# Extella

Extella connects AI models, software tools and devices into working systems. A program that works is checked, saved once, then run again by name with new parameters. A small model that runs a checked program gets the same exact result every time.

## When the Extella tools are connected

1. Call `search_experts` with a short description of the task. Do this first, before writing any code yourself.
2. If a program fits, call `get_expert` to read its parameters.
3. Call `run_expert` with the parameters as JSON. For a long run you get a task id: call `check_task` until it is done.
4. Answer from the program's result. Report its numbers as they are; do not recalculate them.
5. If no program fits, say so and solve the task normally.

## Connect the tools

The tools come from the Extella MCP server, `https://api.extella.ai/mcp/`. It needs an Extella token (Extella app: Library > System > Tokens) and the agent id the token belongs to. Setup for Msty Studio: examples/msty/README.md in github.com/extella-ai/extella-mcp.
