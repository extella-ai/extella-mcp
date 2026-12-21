# Extella in Msty Studio

Extella connects AI models, software tools and devices into working systems. With Extella a small model gets frontier accuracy on exact tasks: it finds a checked program and runs it instead of writing the same logic again.

## 1. Add the Extella tools (Toolbox)

Msty Studio's HTTP option takes a bearer token or OAuth. Extella's server also needs the agent id header, so add it as a **STDIO / JSON** server through the standard `mcp-remote` bridge:

```json
{
  "command": "npx",
  "args": [
    "-y", "mcp-remote", "https://api.extella.ai/mcp/", "--transport", "http-only",
    "--header", "X-Auth-Token:${EXTELLA_TOKEN}",
    "--header", "X-Agent-Id:${EXTELLA_AGENT_ID}",
    "--header", "X-Profile-Id:default"
  ],
  "env": {
    "EXTELLA_TOKEN": "<your Extella token>",
    "EXTELLA_AGENT_ID": "<the token's agent id>"
  }
}
```

Requires Node.js. Add the server to a toolset and pick a model with tool calling (for example Qwen 3.5 9B). If your programs read files on your computer, keep Extella Desktop running.

## 2. Add the skill

Add `https://github.com/extella-ai/extella-mcp` in **Skills > Add GitHub Repo** (the skill is in `skills/extella`). Other agents: `npx skills add extella-ai/extella-mcp`. The skill tells the agent to look for a checked Extella program first.
