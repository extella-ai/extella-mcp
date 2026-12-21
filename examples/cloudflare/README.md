# Extella + Cloudflare Workers AI

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. With Extella a small model gets frontier accuracy on exact tasks: a program that works is checked, saved once, then run again by name with new parameters, instead of the model writing the same logic each time.

Extella exposes these programs (experts) through a remote MCP server at `https://api.extella.ai/mcp/`. This guide gives any Workers AI model with function calling the Extella tools through the OpenAI SDK and the Workers AI OpenAI-compatible endpoint. It runs on the Workers Free plan (10,000 Neurons a day).

## 1. Install

```bash
pip install openai "mcp>=2.4"
```

## 2. Keys

- Cloudflare: in the dashboard open **Workers AI**, select **Use REST API**, then **Create a Workers AI API Token** and copy the token; copy the **Account ID** from the same page. A free account works (Workers Free plan).
- Extella token: Extella app, **Library > System > Tokens**, a token tied to an agent. The model sees only the programs saved under that agent. If your programs read files on your computer, keep Extella Desktop running.

```bash
export CLOUDFLARE_ACCOUNT_ID="<your account id>"
export CLOUDFLARE_API_TOKEN="<your Workers AI token>"
export EXTELLA_API_TOKEN="<your Extella token>"
```

## 3. The tools

| Tool | What it does |
|---|---|
| `search_experts` | Finds saved Extella programs for a task |
| `get_expert` | Reads a program's description, parameters and code |
| `run_expert` | Runs a program with parameters and returns its result |
| `check_task` | Gets the result of a long run |

The Extella server has more tools; small models choose better from a short list, so the example passes only these four.

## 4. Run an agent

```python
import asyncio
import json
import os
import sys

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from openai import OpenAI

EXTELLA = os.environ.get("EXTELLA_API_URL", "https://api.extella.ai")
MODEL = os.environ.get("MODEL", "@cf/google/gemma-4-26b-a4b-it")
TOOLS = {"search_experts", "get_expert", "run_expert", "check_task"}
INSTRUCTIONS = (
    "You can use Extella. Extella programs (experts) are checked programs that run on the user's "
    "computer and can read their files. For any task with files, folders, tables, documents or "
    "calculations, call search_experts first; if an expert fits, run it with run_expert instead of "
    "doing the task yourself. Then answer in plain words."
)


def secret(name: str) -> str:
    path = os.environ.get(f"{name}_FILE")
    value = open(os.path.expanduser(path)).read() if path else os.environ.get(name, "")
    if not value.strip():
        sys.exit(f"Set {name} or {name}_FILE.")
    return value.strip()


def extella_headers(token: str) -> dict:
    # An Extella token belongs to one agent; Extella says which.
    auth = {"X-Auth-Token": token, "X-Profile-Id": "default"}
    r = httpx2.post(f"{EXTELLA}/api/token/validate", json={"token": token}, headers=auth, timeout=30)
    v = r.json() if r.status_code == 200 else {}
    if not v.get("valid") or not v.get("agent_id"):
        sys.exit("Extella says this token is not valid. Create one in the Extella app: Library > System > Tokens.")
    return {**auth, "X-Agent-Id": v["agent_id"]}


async def main(task: str) -> None:
    base = os.environ.get("CLOUDFLARE_BASE_URL") or (
        f"https://api.cloudflare.com/client/v4/accounts/{secret('CLOUDFLARE_ACCOUNT_ID')}/ai/v1"
    )
    client = OpenAI(api_key=secret("CLOUDFLARE_API_TOKEN"), base_url=base)
    headers = extella_headers(secret("EXTELLA_API_TOKEN"))

    http = httpx2.AsyncClient(headers=headers, timeout=httpx2.Timeout(60, read=600))
    async with http, streamable_http_client(f"{EXTELLA}/mcp/", http_client=http) as streams:
        async with ClientSession(*streams[:2]) as mcp:
            await mcp.initialize()
            listed = (await mcp.list_tools()).tools
            tools = [
                {"type": "function", "function": {"name": t.name, "description": t.description or "", "parameters": t.input_schema}}
                for t in listed
                if t.name in TOOLS
            ]

            # Instructions go in the first user message; this works with every model.
            messages = [{"role": "user", "content": f"{INSTRUCTIONS}\n\nTask: {task}"}]
            for _ in range(8):
                effort = os.environ.get("REASONING_EFFORT")  # e.g. "none" for faster tool rounds, if the model supports it
                extra = {"reasoning_effort": effort} if effort else {}
                resp = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, temperature=0, **extra)
                msg = resp.choices[0].message
                messages.append(msg.model_dump(exclude_none=True, include={"role", "content", "tool_calls"}))
                if not msg.tool_calls:
                    print(msg.content)
                    return
                for call in msg.tool_calls:
                    args = json.loads(call.function.arguments or "{}")
                    print(f"-> {call.function.name}({json.dumps(args)[:200]})", file=sys.stderr)
                    result = await mcp.call_tool(call.function.name, args)
                    text = "\n".join(c.text for c in result.content if getattr(c, "type", "") == "text")
                    messages.append({"role": "tool", "tool_call_id": call.id, "content": text[:8000]})
            print("Stopped after 8 steps without a final answer.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('Usage: python cloudflare_extella_mcp.py "your task"')
    asyncio.run(main(" ".join(sys.argv[1:])))
```

```bash
MODEL=@cf/google/gemma-4-26b-a4b-it python cloudflare_extella_mcp.py "Reconcile the fund in /path/to/fund"
```

Any Workers AI model marked "Function calling: Yes" on its model page works; set `MODEL` to its id. Set `REASONING_EFFORT=none` for faster tool rounds if the model supports it.

## What a run looks like

On 22.12.2026, through Workers AI on the free plan, `@cf/google/gemma-4-26b-a4b-it` was asked to reconcile a folder of synthetic fund statements, with no hint about Extella. It called `search_experts`, then `run_expert` with the folder path, and answered with the program's result: 363 positions, 48 breaks, 48 answers, with the breaks by cause matching the program's own report.

```
-> search_experts({"query": "reconcile fund files folders documents"})
-> run_expert({"name": "reconcile_fund", "params": {"path": "/path/to/fund"}})
The reconciliation for the fund is complete.
Total Positions: 363 / Breaks Found: 48 / Answers Provided: 48
```

More examples: https://github.com/extella-ai/extella-mcp
