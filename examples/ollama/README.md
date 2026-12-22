# Extella + Ollama

Extella is an extensible software environment that connects AI models, software tools and devices into working systems.

This example connects a model running in Ollama to the Extella MCP server. The model does not do the work itself: it finds a checked program (an Extella expert), runs it on your computer by name with new parameters, and reports the program's exact result.

## What you need

- [Ollama](https://ollama.com) with a model that supports tool calling. Tested with `qwen3.5:9b`:
  ```bash
  ollama pull qwen3.5:9b
  ```
- Python 3.10 or newer.
- An Extella token for an agent that has the programs you want to run. Create it in the Extella app: Library > System > Tokens. Save it to a file and keep the file private:
  ```bash
  chmod 600 ~/.extella/agent.token
  ```
- Extella Desktop running on the computer where the programs should run.

## Run

```bash
pip install openai "mcp>=2.4"
export EXTELLA_API_TOKEN_FILE=~/.extella/agent.token
python ollama_extella_mcp.py "Reconcile the fund in ~/funds/f268. How many positions, breaks and answers, and what are the causes?"
```

Settings:

| Variable | Default | What it does |
|---|---|---|
| `MODEL` | `qwen3.5:9b` | any Ollama model with tool calling |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Ollama's OpenAI-compatible endpoint |
| `EXTELLA_API_TOKEN_FILE` or `EXTELLA_API_TOKEN` | none | your Extella agent token |

The script shows the model only four Extella tools: `search_experts`, `get_expert`, `run_expert` and `check_task`. With all of Extella's tools in view, a 9B model is more likely to pick the wrong one.

## What a run looks like

![A run in Terminal: the model calls search_experts and run_expert, then reports 363 positions, 48 breaks and 48 answers by cause](ollama-run.jpg)

The program wrote `report.json` in the fund folder. The model's answer matches it number for number:

![report.json for the same fund, and ollama ps showing qwen3.5:9b on the GPU](ollama-report.jpg)

## Tested on 22.12.2026

Ollama 0.40.25 on a Mac, `qwen3.5:9b` (6.6 GB), context 32768. Four synthetic funds of 363 positions each:

| Fund | Tools the model called | Answer | Matches report.json |
|---|---|---|---|
| f265 | search_experts, get_expert, run_expert, check_task | 363 positions, 47 breaks, 47 answers, 10 causes | yes |
| f266 | search_experts, run_expert | 363, 48, 48, 10 causes | yes |
| f267 | search_experts, run_expert | 363, 48, 48, 9 causes | yes |
| f268 | search_experts, run_expert | 363, 48, 48, 7 causes | yes |

No hints were given beyond the instruction in the script. One run takes about two minutes.

## What to know

- **Empty answer.** Qwen 3.5 in Ollama sometimes leaves the answer text empty and puts the answer in the `reasoning` field. The script prints `reasoning` when the content is empty. Before that fix, one run ended with an empty line.
- **Long programs.** `run_expert` may answer "deferred" with a `task_id`. The model then calls `check_task` to get the result; keep that tool in the list.
- **Permission window.** Extella Desktop asks before a program runs on your computer. With an agent's own token you can allow it once for that agent.
