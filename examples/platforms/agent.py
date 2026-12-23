"""
Extella with a helpdesk or CRM: a small model finds a checked program and runs it through the Extella MCP server.

  pip install openai "mcp>=2.4"
  export EXTELLA_API_TOKEN_FILE=~/.extella/agent.token
  python agent.py "Check the return request in Gorgias ticket 5001"

Model: Ollama by default. Any OpenAI-compatible API works: set OPENAI_BASE_URL, MODEL and OPENAI_API_KEY_FILE.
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
    "computer and can reach their helpdesk, CRM and books. For any task with tickets, conversations, deals, leads, "
    "bank transactions or calculations, call search_experts first; if an expert fits, run it with run_expert instead of "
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
    # Ollama needs no key; the SDK wants a non-empty one.
    base = os.environ.get("OPENAI_BASE_URL", "http://localhost:11434/v1")
    key = secret("OPENAI_API_KEY") if os.environ.get("OPENAI_API_KEY_FILE") or os.environ.get("OPENAI_API_KEY") else "ollama"
    client = OpenAI(api_key=key, base_url=base)
    used = [0, 0]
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
                used[0] += resp.usage.prompt_tokens
                used[1] += resp.usage.completion_tokens
                messages.append(msg.model_dump(exclude_none=True, include={"role", "content", "tool_calls"}))
                if not msg.tool_calls:
                    # Thinking models in Ollama may leave content empty and put the answer in "reasoning".
                    print(msg.content or (msg.model_extra or {}).get("reasoning") or "")
                    print(f"tokens: {used[0]} in, {used[1]} out", file=sys.stderr)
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
        sys.exit('Usage: python agent.py "your task"')
    asyncio.run(main(" ".join(sys.argv[1:])))
