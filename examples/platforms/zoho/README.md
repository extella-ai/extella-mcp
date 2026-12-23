# Extella + Zoho Books: matching bank transactions with invoices

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. Its core lets you configure and change how each module runs, from document processing to controlling sensors and robots.

The model does not decide anything here. It finds a checked program, `zoho_books_match`, runs it through the Extella MCP server and reports the result. The program reads uncategorized bank transactions (`GET /books/v3/banktransactions`) and open invoices (`GET /books/v3/invoices`), and sorts every transaction: match, match_with_fee, match_by_name, partial, overpaid, duplicate or human. Read only.

## Run

Run the commands from `examples/platforms`, one folder up from this page.

1. Put the connection into `~/.config/extella-examples/zoho.json` and keep the file private (`chmod 600`):

   ```json
   {"base_url": "https://www.zohoapis.com", "access_token": "...", "organization_id": "..."}
   ```

2. Save the program to your Extella agent (token: Extella app, Library > System > Tokens):

   ```bash
   export EXTELLA_API_TOKEN_FILE=~/.extella/agent.token
   python save_programs.py zoho
   ```

3. Ask, with Extella Desktop running:

   ```bash
   pip install openai "mcp>=2.4"
   python agent.py "Match the bank transactions of Zoho Books account 46000000001 with open invoices. What needs a person?"
   ```

   By default `agent.py` uses Ollama with `qwen3.5:9b`. Our runs used `qwen/qwen3.5-35b-a3b` through OpenRouter: set `OPENAI_BASE_URL`, `MODEL` and `OPENAI_API_KEY_FILE`.

## Good to know

- The keys stay in the file on your computer. The model never sees them.
- Take transaction numbers from the program's result, not from the model's text: in one run the model dropped digits from long numbers. Tested with `qwen/qwen3.5-35b-a3b`, a model Zoho also hosts for its agents; other examples use `qwen/qwen3.5-9b`.
- The rules in `expert.py` are an example. Replace them with your own policy.

## Tested on 23.12.2026

- The program alone, on synthetic cases with known answers: 10 of 10 accounts, 27 transactions each.
- The whole path (model, Extella MCP server, program), last run of each case after fixes: 2 of 2 runs gave the right decisions. In one of them the model's text had wrong transaction numbers and counts.
- The API was a local stand-in (`mock_servers.py`) that answers in the shape of Zoho's public documentation. **It has not been run against a live Zoho Books account yet.**
