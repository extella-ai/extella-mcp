# Extella MCP server

Extella is an execution layer for AI agents. The model writes a deterministic program (an Extella expert) once, and the program then applies the rules every time, so even small local models give accurate, repeatable results.

This repository holds the listing of the Extella remote MCP server in the [official MCP Registry](https://registry.modelcontextprotocol.io). The server itself is hosted by Extella; there is nothing to install.

## Connect

- URL: `https://api.extella.ai/mcp/`
- Transport: streamable HTTP
- Headers:
  - `X-Auth-Token`: your Extella API token. Create it in the Extella app: Library, System, Tokens.
  - `X-Agent-Id`: the id of the Extella agent the token belongs to.
  - `X-Profile-Id`: `default`

Keep the token out of shared config files and out of chats.

Website: https://extella.ai
