"""
Extella + OpenRouter: a small agent loop.

Any OpenRouter model with tool calling (for example qwen/qwen3.5-9b) gets five
Extella tools: search_experts, get_expert, run_expert, check_task, save_expert.
The model finds a checked Extella program and runs it instead of redoing the logic.

Keys are read from the environment or from files, never printed:
  OPENROUTER_API_KEY  or the file named by --openrouter-key-file
  EXTELLA_API_TOKEN   or the file named by --extella-token-file

Usage:
  python extella_openrouter.py "Reconcile the fund in /path/to/folder"
  python extella_openrouter.py --model google/gemma-4-31b-it "..."
  python extella_openrouter.py --base-url http://localhost:1234/v1 --model qwen3.5-9b "..."   # LM Studio
"""

import argparse
import asyncio
import json
import os
import sys
import time

import aiohttp

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extella_tool import Tools  # noqa: E402

OPENROUTER_URL = "https://openrouter.ai/api/v1"
# App attribution: OpenRouter lists requests with these headers under the Extella app page,
# openrouter.ai/apps?url=https://extella.ai
APP_HEADERS = {
    "HTTP-Referer": "https://extella.ai",
    "X-OpenRouter-Title": "Extella",
    "X-OpenRouter-Categories": "agent-framework,workflow-automation",
}

SYSTEM = (
    "You can use Extella. Extella programs (experts) are checked programs that run on the "
    "user's computer and can read their files. For any task with files, folders, tables, "
    "documents or calculations, call search_experts first; if an expert fits, run it with "
    "run_expert instead of doing the task yourself. Then answer in plain words."
)


def _fn(name, description, props, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": props, "required": required},
        },
    }


TOOLS = [
    _fn(
        "search_experts",
        "CALL THIS FIRST for any task with files, folders, tables, documents or calculations. "
        "Finds saved Extella programs (experts) that run on the user's computer.",
        {"query": {"type": "string", "description": 'A few plain words about the task, e.g. "reconcile fund statements".'}},
        ["query"],
    ),
    _fn(
        "get_expert",
        "Reads one saved Extella program: description, parameters and code.",
        {"name": {"type": "string", "description": "The program's exact name from search_experts."}},
        ["name"],
    ),
    _fn(
        "run_expert",
        "Runs a saved, checked Extella program by name and returns its result.",
        {
            "name": {"type": "string", "description": "The program's exact name from search_experts."},
            "params": {"type": "string", "description": 'Parameters as a JSON object, e.g. {"folder": "/Users/me/fund"}.'},
        },
        ["name", "params"],
    ),
    _fn(
        "check_task",
        "Gets the result of an Extella program that run_expert reported as still running.",
        {"task_id": {"type": "string", "description": "The task_id run_expert returned."}},
        ["task_id"],
    ),
    _fn(
        "save_expert",
        "Saves a new program to the user's Extella library. Works only with --allow-save.",
        {
            "name": {"type": "string"},
            "description": {"type": "string"},
            "code": {"type": "string"},
        },
        ["name", "description", "code"],
    ),
]


def _read_secret(env_name, path):
    if path:
        with open(os.path.expanduser(path)) as f:
            return f.read().strip()
    return os.environ.get(env_name, "").strip()


async def _status(event):
    d = event.get("data") or {}
    if d.get("description"):
        print(f"  · {d['description']}", file=sys.stderr)


async def run(args):
    is_openrouter = args.base_url.rstrip("/") == OPENROUTER_URL
    api_key = _read_secret("OPENROUTER_API_KEY", args.openrouter_key_file) if is_openrouter else "lm-studio"
    if not api_key:
        sys.exit("Set OPENROUTER_API_KEY or pass --openrouter-key-file.")

    tools = Tools()
    tools.valves.EXTELLA_API_TOKEN = _read_secret("EXTELLA_API_TOKEN", args.extella_token_file)
    tools.valves.ALLOW_SAVE = args.allow_save
    if not tools.valves.EXTELLA_API_TOKEN:
        sys.exit("Set EXTELLA_API_TOKEN or pass --extella-token-file.")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if is_openrouter:
        headers.update(APP_HEADERS)

    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": args.prompt}]
    calls = []
    start = time.monotonic()
    timeout = aiohttp.ClientTimeout(total=600)
    async with aiohttp.ClientSession(timeout=timeout) as s:
        for _ in range(args.max_steps):
            body = {"model": args.model, "messages": messages, "tools": TOOLS, "temperature": 0}
            if not args.think:
                if is_openrouter:
                    body["reasoning"] = {"enabled": False}
                else:
                    body["reasoning_effort"] = "none"
            async with s.post(args.base_url.rstrip("/") + "/chat/completions", json=body, headers=headers) as r:
                text = await r.text()
                if r.status >= 400:
                    sys.exit(f"Model API answered {r.status}: {text[:400].replace(api_key, '[key hidden]')}")
                data = json.loads(text)
            msg = data["choices"][0]["message"]
            messages.append({k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")})
            tcs = msg.get("tool_calls") or []
            if not tcs:
                print(msg.get("content") or "")
                break
            for tc in tcs:
                name = tc["function"]["name"]
                try:
                    a = json.loads(tc["function"].get("arguments") or "{}")
                except ValueError:
                    a = {}
                print(f"→ {name}({json.dumps(a, ensure_ascii=False)[:200]})", file=sys.stderr)
                calls.append(name)
                fn = getattr(tools, name, None) if name in {t["function"]["name"] for t in TOOLS} else None
                if fn is None:
                    out = f"Unknown tool {name}."
                else:
                    if name == "run_expert" and isinstance(a.get("params"), dict):
                        a["params"] = json.dumps(a["params"])
                    try:
                        out = await fn(**a, __event_emitter__=_status)
                    except TypeError as e:
                        out = f"Bad arguments for {name}: {e}"
                messages.append({"role": "tool", "tool_call_id": tc["id"], "content": out})
        else:
            print("Stopped after --max-steps without a final answer.")
    print(f"\n[{args.model}, tools called: {', '.join(calls) or 'none'}, {time.monotonic() - start:.0f} s]", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description="Extella + OpenRouter agent")
    p.add_argument("prompt")
    p.add_argument("--model", default="qwen/qwen3.5-9b")
    p.add_argument("--base-url", default=OPENROUTER_URL)
    p.add_argument("--openrouter-key-file")
    p.add_argument("--extella-token-file")
    p.add_argument("--allow-save", action="store_true")
    p.add_argument("--think", action="store_true", help="leave model reasoning on")
    p.add_argument("--max-steps", type=int, default=8)
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()
