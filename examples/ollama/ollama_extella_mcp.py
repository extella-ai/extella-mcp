"""
Extella + Ollama through the Extella MCP server, with the OpenAI SDK.

The model runs on your computer in Ollama; Extella programs run there too.

  ollama pull qwen3.5:9b
  pip install openai "mcp>=2.4"
  export EXTELLA_API_TOKEN=...
  python ollama_extella_mcp.py "Reconcile the fund in /path/to/fund"

The key can also come from a file: EXTELLA_API_TOKEN_FILE.
"""

import asyncio
import json
import os
import sys

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from openai import OpenAI

EXTELLA = os.environ.get("EXTELLA_API_URL", "https://api.extella.ai")
MODEL = os.environ.get("MODEL", "qwen3.5:9b")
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
    # Any Ollama model with tool calling. Ollama needs no key; the SDK wants a non-empty one.
    base = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    client = OpenAI(api_key="ollama", base_url=base)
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
                    # Thinking models in Ollama may leave content empty and put the answer in "reasoning".
                    print(msg.content or (msg.model_extra or {}).get("reasoning") or "")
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
        sys.exit('Usage: python ollama_extella_mcp.py "your task"')
    asyncio.run(main(" ".join(sys.argv[1:])))
