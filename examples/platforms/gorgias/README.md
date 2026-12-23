# Extella + Gorgias: return requests

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. Its core lets you configure and change how each module runs, from document processing to controlling sensors and robots.

The model does not decide anything here. It finds a checked program, `gorgias_return_check`, runs it through the Extella MCP server and reports the result. The program reads the ticket (`GET /api/tickets/{id}`) and its messages (`GET /api/messages`), finds the order in a CSV export of your orders, applies the return policy and gives the decision and the exact refund. With writing allowed it leaves an internal note (`POST /api/tickets/{id}/messages`, channel `internal-note`). It never messages the customer.

## Run

Run the commands from `examples/platforms`, one folder up from this page.

1. Put the connection into `~/.config/extella-examples/gorgias.json` and keep the file private (`chmod 600`):

   ```json
   {"base_url": "https://YOUR-DOMAIN.gorgias.com", "email": "you@store.com", "api_key": "...", "orders_csv": "~/orders.csv"}
   ```

2. Save the program to your Extella agent (token: Extella app, Library > System > Tokens):

   ```bash
   export EXTELLA_API_TOKEN_FILE=~/.extella/agent.token
   python save_programs.py gorgias
   ```

3. Ask, with Extella Desktop running:

   ```bash
   pip install openai "mcp>=2.4"
   python agent.py "Check the return request in Gorgias ticket 5001. What do we do and how much do we refund?"
   ```

   By default `agent.py` uses Ollama with `qwen3.5:9b`. Our runs used `qwen/qwen3.5-9b` through OpenRouter: set `OPENAI_BASE_URL`, `MODEL` and `OPENAI_API_KEY_FILE`.

## Good to know

- The keys stay in the file on your computer. The model never sees them.
- Writing is off. A model can pass `write=true`, but nothing is written until you add `"allow_write": true` to the connection file.
- `orders_csv` needs the columns order, email, sku, item, price, qty, discount_pct, delivered, final_sale, vip.
- The rules in `expert.py` are an example. Replace them with your own policy.

## Tested on 23.12.2026

- The program alone, on synthetic cases with known answers: 20 of 20 right.
- The whole path (model, Extella MCP server, program), last run of each case after fixes: 2 of 2 runs right.
- The API was a local stand-in (`mock_servers.py`) that answers in the shape of Gorgias's public documentation. **It has not been run against a live Gorgias account yet.**
