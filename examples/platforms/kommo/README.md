# Extella + Kommo: lead scoring

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. Its core lets you configure and change how each module runs, from document processing to controlling sensors and robots.

The model does not decide anything here. It finds a checked program, `kommo_lead_qualify`, runs it through the Extella MCP server and reports the result. The program reads leads (`GET /api/v4/leads`), scores them by fixed rules and routes them: hot, warm, cold, not_served, competitor. With writing allowed it sets the status and adds a tag (`PATCH /api/v4/leads/{id}`).

## Run

Run the commands from `examples/platforms`, one folder up from this page.

1. Put the connection into `~/.config/extella-examples/kommo.json` and keep the file private (`chmod 600`):

   ```json
   {"base_url": "https://YOUR-SUBDOMAIN.kommo.com", "access_token": "...", "countries": ["US", "MX"], "competitors": [], "status_by_route": {"hot": 11, "warm": 12, "cold": 13, "not_served": 14, "competitor": 14}}
   ```

2. Save the program to your Extella agent (token: Extella app, Library > System > Tokens):

   ```bash
   export EXTELLA_API_TOKEN_FILE=~/.extella/agent.token
   python save_programs.py kommo
   ```

3. Ask, with Extella Desktop running:

   ```bash
   pip install openai "mcp>=2.4"
   python agent.py "Qualify Kommo leads 3001, 3002, 3003, 3004, 3005."
   ```

   By default `agent.py` uses Ollama with `qwen3.5:9b`. Our runs used `qwen/qwen3.5-9b` through OpenRouter: set `OPENAI_BASE_URL`, `MODEL` and `OPENAI_API_KEY_FILE`.

## Good to know

- The keys stay in the file on your computer. The model never sees them.
- Writing is off. A model can pass `write=true`, but nothing is written until you add `"allow_write": true` to the connection file.
- The rules read the custom fields Company size, Source, Last message, Decision maker, Country and Email by name.
- The rules in `expert.py` are an example. Replace them with your own policy.

## Tested on 23.12.2026

- The program alone, on synthetic cases with known answers: 20 of 20 right.
- The whole path (model, Extella MCP server, program), last run of each case after fixes: 2 of 2 runs right.
- The API was a local stand-in (`mock_servers.py`) that answers in the shape of Kommo's public documentation. **It has not been run against a live Kommo account yet.**
