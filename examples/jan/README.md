# Extella + Jan

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. With Extella a small model gets frontier accuracy on exact tasks: a program that works is checked, saved once, then run again by name with new parameters, instead of the model writing the same logic each time.

[Jan](https://jan.ai) is an open-source desktop app for chatting with local and remote models. It connects to MCP servers over HTTP with custom headers, so the Extella MCP server plugs in directly, with no bridge.

## 1. What you need

- Jan 0.8.8 or later (`brew install --cask jan` on macOS, or the installer from jan.ai)
- An Extella token tied to an agent: Extella app, **Library > System > Tokens**, and that agent's id
- A model with tool calling. Tested: `qwen3.5-9b` from LM Studio, added in Jan as a custom OpenAI-compatible provider (`http://localhost:1234/v1`), with **Tools** switched on in the model's capabilities.
- If your programs read files on your computer, keep Extella Desktop running.

## 2. Add the server

**Settings → MCP Servers → + Add MCP Server**

- Name: `extella`
- Transport: `HTTP`
- URL: `https://api.extella.ai/mcp/`
- Headers: `X-Auth-Token` = your token, `X-Agent-Id` = the agent id, `X-Profile-Id` = `default`

The same entry in `mcp_config.json` in Jan's data folder (keep the file private, it holds the token). A full example with the timeout and routing settings: [`mcp_config.example.json`](mcp_config.example.json).

```json
"extella": {
  "type": "http",
  "url": "https://api.extella.ai/mcp/",
  "headers": {
    "X-Auth-Token": "<your Extella token>",
    "X-Agent-Id": "<agent id>",
    "X-Profile-Id": "default"
  },
  "active": true
}
```

## 3. Three settings

1. **Settings → MCP Servers → Tool call timeout: 120.** The default 30 seconds cuts off a program run that is still working.
2. **Smart MCP tool routing: off** when Extella is your only server.
3. **Four tools only.** In the chat box: tools menu → extella → All Tools off → switch on `search_experts`, `get_expert`, `run_expert`, `check_task`. Turn off Jan's built-in shell and web search for this chat.

## 4. Ask

```
Reconcile the fund in /path/to/fund
```

## What a run looks like

On 22.12.2026, Jan 0.8.8 on macOS, model `qwen3.5-9b` (LM Studio), a folder of synthetic fund statements, no mention of Extella in the request:

```
-> search_experts({"query": "fund reconciliation", "limit": 5})
   (it may also read the program with get_expert)
-> run_expert({"name": "reconcile_fund", "params": {"path": "/path/to/fund"}})   # deferred
-> check_task({"task_id": "..."})
```

The model answered with the program's result: 363 positions, 48 breaks, 48 answers, and a table of breaks by cause that matched the program's own report line by line (price mismatch 13, human 9, unsettled trade 6, transposition 4, FX 4, partial settlement 4, split not booked 3, unbooked position 3, not at custodian 2).

![The answer in Jan](jan-run.jpg)

What did not work, so you don't repeat it:

- With all 42 Extella tools on and Jan's shell on, the model tried the shell first, then wandered into profile and agent tools.
- With smart routing on, the model said it had no suitable tools.
- With the 30-second timeout, `run_expert` was cut off; the program still finished and wrote its report, but the model never saw the result.
