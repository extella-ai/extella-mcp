# Extella + opencode

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. With Extella a small model gets frontier accuracy on exact tasks: a program that works is checked, saved once as an Extella expert, then run again by name with new parameters, instead of the model writing the same logic each time.

[opencode](https://opencode.ai) is an open-source coding agent for the terminal. This folder has two ways to connect it to the Extella MCP server:

- **`opencode-extella`, a plugin for opencode V2.** One command, nothing to edit by hand.
- **A config entry** for opencode V1, or for V2 without plugins: [`config/`](https://github.com/extella-ai/extella-mcp/tree/main/examples/opencode/config).

## What the plugin does

- connects Extella's MCP (`https://api.extella.ai/mcp/`) with your token and finds the agent id for that token by itself;
- hides `create_agent` and every tool that starts with `delete_` or `remove_`, and refuses them if a model calls them by name;
- tells the model to search for an existing Extella expert before it calculates or checks rules itself;
- if the token is missing or wrong, tells the model what to fix, so it can tell you.

## 1. What you need

- opencode V2 (`opencode --version` shows 2.x). For V1 see [section 4](#4-without-the-plugin-opencode-v1-or-v2).
- An Extella token tied to an agent: Extella app, **Library > System > Tokens**. Use an agent token, not the account token: with the account token Extella Desktop asks to allow every run. Save it to a file and keep the file private:

  ```bash
  mkdir -p ~/.extella && chmod 700 ~/.extella
  pbpaste > ~/.extella/agent.token && chmod 600 ~/.extella/agent.token   # macOS, after copying the token
  ```

- A model with tool calling.
- If your programs read files on your computer, keep Extella Desktop running.

## 2. Install

```bash
opencode plugin add opencode-extella
```

Restart opencode. Extella's tools show up as `extella_search_experts`, `extella_run_expert` and so on.

From source instead of npm:

```bash
git clone https://github.com/extella-ai/extella-mcp && cd extella-mcp/examples/opencode
npm ci && npm test        # builds, then checks against a fake Extella; ends with ALL PASSED
```

and add the folder to `opencode.jsonc`: `"plugins": ["/path/to/extella-mcp/examples/opencode"]`.

## 3. Settings

Environment variables, or `options` in the plugin's entry in `opencode.jsonc`:

| Option | Environment | Default |
|---|---|---|
| `token` | `EXTELLA_API_TOKEN` | |
| `tokenFile` | `EXTELLA_API_TOKEN_FILE` | `~/.extella/agent.token`, then `~/.extella/api_token.txt` |
| `agentId` | `EXTELLA_AGENT_ID` | found from the token |
| `profileId` | `EXTELLA_PROFILE_ID` | `default` |
| `device` | `EXTELLA_DEVICE` | none: Extella runs the program where the agent may run it |
| `mcpUrl` | `EXTELLA_MCP_URL` | `https://api.extella.ai/mcp/` |
| `showDestructive` | `EXTELLA_SHOW_DESTRUCTIVE=1` | `false` |
| `hint` | | `true` |

With an agent token Extella's device list comes back empty. That is expected: run experts without a device, or set `EXTELLA_DEVICE` to pick one.

## 4. Without the plugin: opencode V1 or V2

Add Extella as a remote MCP server. The token and agent id come from the environment, so the config file holds no secret:

```bash
export EXTELLA_API_TOKEN=$(cat ~/.extella/agent.token)
export EXTELLA_AGENT_ID=$(sh config/agent-id.sh)   # prints the agent id for the token
```

- opencode V2: merge [`config/opencode-v2.jsonc`](https://github.com/extella-ai/extella-mcp/blob/main/examples/opencode/config/opencode-v2.jsonc) into `~/.config/opencode/opencode.jsonc` or a project's `opencode.jsonc`.
- opencode V1: merge [`config/opencode-v1.json`](https://github.com/extella-ai/extella-mcp/blob/main/examples/opencode/config/opencode-v1.json) into `opencode.json`.

Both hide the tools that create agents or delete data, and both load [`config/extella.md`](https://github.com/extella-ai/extella-mcp/blob/main/examples/opencode/config/extella.md) as instructions: copy it to `~/.config/opencode/extella.md`.

## What was tested

On 18.12.2026 the plugin and both config entries ran inside real opencode 2.6.3 and 1.19.6 binaries against a fake Extella server and a fake model ([`test/mock-extella.mjs`](https://github.com/extella-ai/extella-mcp/blob/main/examples/opencode/test/mock-extella.mjs)): the headers reach the server, the agent id is found from the token, `extella_run_expert` is called and its result reaches the model, the model does not see `create_agent`, `delete_*` or `remove_*`, a direct call to `extella_delete_expert` is refused, and the "search for an expert first" hint is in the system prompt. It has not yet been run against the live Extella service with a real model. The same Extella MCP server is tested live with [Jan](https://github.com/extella-ai/extella-mcp/tree/main/examples/jan) and [Ollama](https://github.com/extella-ai/extella-mcp/tree/main/examples/ollama).

MIT
