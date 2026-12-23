# Extella + Pipedrive: pipeline check

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. Its core lets you configure and change how each module runs, from document processing to controlling sensors and robots.

The model does not decide anything here. It finds a checked program, `pipedrive_pipeline_check`, runs it through the Extella MCP server and reports the result. The program reads every open deal of a pipeline (`GET /api/v2/deals`) and the activities (`GET /api/v2/activities`), and flags stale deals, passed close dates, missing next steps and missing values. With writing allowed it adds a note to each flagged deal (`POST /api/v1/notes`).

## Run

Run the commands from `examples/platforms`, one folder up from this page.

1. Put the connection into `~/.config/extella-examples/pipedrive.json` and keep the file private (`chmod 600`):

   ```json
   {"base_url": "https://YOUR-COMPANY.pipedrive.com", "api_token": "...", "idle_days_by_stage": {"1": 7, "2": 10, "3": 14, "4": 21}}
   ```

2. Save the program to your Extella agent (token: Extella app, Library > System > Tokens):

   ```bash
   export EXTELLA_API_TOKEN_FILE=~/.extella/agent.token
   python save_programs.py pipedrive
   ```

3. Ask, with Extella Desktop running:

   ```bash
   pip install openai "mcp>=2.4"
   python agent.py "Check Pipedrive pipeline 1. How many deals need attention and why?"
   ```

   By default `agent.py` uses Ollama with `qwen3.5:9b`. Our runs used `qwen/qwen3.5-9b` through OpenRouter: set `OPENAI_BASE_URL`, `MODEL` and `OPENAI_API_KEY_FILE`.

## Good to know

- The keys stay in the file on your computer. The model never sees them.
- Writing is off. A model can pass `write=true`, but nothing is written until you add `"allow_write": true` to the connection file.
- The model sees only the totals and the top deals, so the number of tokens hardly grows with the pipeline. Put your own stage ids into `idle_days_by_stage`; the no-value rule applies to stage ids of 2 and higher, change it in `expert.py` for your pipeline.
- The rules in `expert.py` are an example. Replace them with your own policy.

## Tested on 23.12.2026

- The program alone, on synthetic cases with known answers: 10 of 10 pipelines right.
- The whole path (model, Extella MCP server, program), last run of each case after fixes: 2 of 2 runs right.
- The API was a local stand-in (`mock_servers.py`) that answers in the shape of Pipedrive's public documentation. **It has not been run against a live Pipedrive account yet.**
