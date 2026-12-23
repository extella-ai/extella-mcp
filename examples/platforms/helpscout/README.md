# Extella + Help Scout: subscription refunds

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. Its core lets you configure and change how each module runs, from document processing to controlling sensors and robots.

The model reads what the customer asks for; the program decides the refund. The model finds a checked program, `helpscout_refund_check`, runs it through the Extella MCP server and reports the result. The program reads the conversation (`GET /v3/conversations/{id}?embed=threads`), finds the payments in a CSV export of your billing, and computes the refund: full, prorated, second charge or none. With writing allowed it adds a note (`POST /v2/conversations/{id}/notes`). It never messages the customer.

## Run

Run the commands from `examples/platforms`, one folder up from this page.

1. Put the connection into `~/.config/extella-examples/helpscout.json` and keep the file private (`chmod 600`):

   ```json
   {"base_url": "https://api.helpscout.net", "access_token": "...", "payments_csv": "~/payments.csv"}
   ```

2. Save the program to your Extella agent (token: Extella app, Library > System > Tokens):

   ```bash
   export EXTELLA_API_TOKEN_FILE=~/.extella/agent.token
   python save_programs.py helpscout
   ```

3. Ask, with Extella Desktop running:

   ```bash
   pip install openai "mcp>=2.4"
   python agent.py "Help Scout conversation 8012: the customer wants a refund. What do we owe them?"
   ```

   By default `agent.py` uses Ollama with `qwen3.5:9b`. Our runs used `qwen/qwen3.5-9b` through OpenRouter: set `OPENAI_BASE_URL`, `MODEL` and `OPENAI_API_KEY_FILE`.

## Good to know

- The keys stay in the file on your computer. The model never sees them.
- Writing is off. A model can pass `write=true`, but nothing is written until you add `"allow_write": true` to the connection file.
- The program does not take the model's word for what the customer asked. It needs an exact quote from the conversation, and refuses without one. Before this check the model once guessed "cancel" for a double charge and answered that nothing was owed. `payments_csv` needs the columns email, paid, amount, plan, refunded. Access tokens live 48 hours; refresh them with your app's credentials.
- The rules in `expert.py` are an example. Replace them with your own policy.

## Tested on 23.12.2026

- The program alone, on synthetic cases with known answers: 20 of 20 right.
- The whole path (model, Extella MCP server, program), last run of each case after fixes: 5 of 5 runs right.
- The API was a local stand-in (`mock_servers.py`) that answers in the shape of Help Scout's public documentation. **It has not been run against a live Help Scout account yet.**
