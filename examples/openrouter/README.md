# Extella + OpenRouter

Extella is an extensible software environment that connects AI models, software tools and devices into working systems. Its core lets you configure and change how each module runs, from document processing to controlling sensors and robots.

With Extella a small model gets frontier accuracy on exact tasks: a program that works is checked, saved once, then run again by name with new parameters, instead of the model writing the same logic again each time.

This example gives any [OpenRouter](https://openrouter.ai) model with tool calling the Extella tools, so the model finds a checked Extella program (an expert) and runs it:

- `search_experts`: find a saved program for the task
- `get_expert`: read a program's code and parameters
- `run_expert`: run it with parameters, for example a folder on your computer
- `check_task`: get the result of a long run

## What you need

- An OpenRouter API key: [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys). You bring your own key; requests go from your machine to OpenRouter.
- An Extella API token: in the Extella app open **Library > System > Tokens** and create a token tied to an agent. The tools see only the programs saved under that agent.
- Extella Desktop running, if your programs work with files on your computer.

## Run with the OpenRouter Agent SDK (Node.js 20+)

The SDK connects to the Extella remote MCP server, `https://api.extella.ai/mcp/`.

```bash
cd examples/openrouter
npm install
export OPENROUTER_API_KEY=...      # or OPENROUTER_API_KEY_FILE=~/.openrouter/api_key
export EXTELLA_API_TOKEN=...       # or EXTELLA_API_TOKEN_FILE=path/to/token
node agent.mjs "Reconcile the fund in /path/to/fund"
```

Another model: `MODEL=google/gemma-4-31b-it node agent.mjs "..."`.

## Run with Python (no SDK)

`python/extella_openrouter.py` calls the OpenRouter chat completions API directly and adds `save_expert` behind `--allow-save`.

```bash
cd examples/openrouter/python
uv run --python 3.12 --with aiohttp --with pydantic python extella_openrouter.py \
  --openrouter-key-file ~/.openrouter/api_key --extella-token-file path/to/token \
  "Reconcile the fund in /path/to/fund"
```

The same script works with a local OpenAI-compatible server such as LM Studio: `--base-url http://localhost:1234/v1 --model qwen3.5-9b`.

## Tested on 21 December 2026

`qwen/qwen3.5-9b` through OpenRouter, a prompt without hints: "Reconcile the fund in <folder>" (synthetic test data). In both versions the model called `search_experts`, then `run_expert`, and answered with the program's result: 363 positions, 48 breaks, 48 answers, the same cause counts as the program's own report.

| version | time end to end |
|---|---|
| Agent SDK + Extella MCP | 38 s |
| Python, chat completions | 43 s |

Keys are read from the environment or from files and are never printed or sent to the model. Requests carry OpenRouter app attribution headers (`HTTP-Referer: https://extella.ai`, `X-OpenRouter-Title: Extella`, categories `cli-agent,personal-agent`), so usage shows on the Extella app page in OpenRouter rankings. If you build your own app from this example, put your own site and name there.
