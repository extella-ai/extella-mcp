# Extella + Docker MCP Toolkit

[Extella](https://extella.ai) is an execution layer for AI agents. The model writes a deterministic program (an Extella expert) once, then the program applies the rules every time, so small local models, for example Qwen in Docker Model Runner, get accurate, repeatable results.

[Docker MCP Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/) in Docker Desktop runs MCP servers and connects them to your clients. Docker's public catalog repository (`docker/mcp-registry`) was archived on 17.12.2026, so Extella is not in Docker's built-in catalog. You can still add it yourself as a local catalog entry. It takes about 15 minutes.

## 1. What you need

- Docker Desktop with **MCP Toolkit** turned on (Settings → Beta features)
- Go 1.24 or later (`brew install go` on macOS) and git
- An Extella **agent token** (Extella app: **Library > System > Tokens**) and that agent's id. Use an agent token, not the account token: with an account token Extella Desktop asks for permission on every run.

## 2. Build a catalog with the Extella entry

Docker's catalog tool still works from the archived repository:

```bash
git clone --depth 1 https://github.com/docker/mcp-registry && cd mcp-registry
mkdir -p servers/extella
curl -fsSL https://raw.githubusercontent.com/extella-ai/extella-mcp/main/examples/docker/server.yaml -o servers/extella/server.yaml
echo '[]' > servers/extella/tools.json
echo 'Docs: https://extella.ai/' > servers/extella/readme.md

go run ./cmd/validate --name extella   # should finish without errors
go run ./cmd/catalog extella           # writes catalogs/extella/catalog.yaml
```

The entry is [`server.yaml`](server.yaml) in this folder: a remote server at `https://api.extella.ai/mcp/` over streamable HTTP, with the token and agent id read from Docker secrets.

## 3. Import it into Docker Desktop

Importing replaces Docker's default catalog until you reset it, and the reset turns off servers you had enabled. Save the list first:

```bash
docker mcp server ls > ~/mcp-servers-before.txt
docker mcp catalog import $PWD/catalogs/extella/catalog.yaml
```

Docker Desktop → MCP Toolkit → Catalog should now show an **Extella** card.

## 4. Add the token and the agent id

Type the token hidden, so it stays out of your shell history. Extella's token check returns the agent id:

```bash
read -s -p "Extella agent token: " T; echo
curl -s -X POST https://api.extella.ai/api/token/validate -H 'Content-Type: application/json' -d "{\"token\":\"$T\"}"
# look for "valid": true and "agent_id"
printf %s "$T" | docker mcp secret set extella.api_token
printf %s "<agent_id>" | docker mcp secret set extella.agent_id
unset T
```

You can also enter both on the Extella card in Docker Desktop, on the Configuration tab.

## 5. Enable and check

```bash
docker mcp server enable extella
docker mcp tools ls
```

The list should include Extella tools such as `run_expert`. The connection answers even with a wrong token, so make one real call to a read-only tool, for example:

```bash
docker mcp tools call list_profiles
```

It should return your own profiles. A wrong token returns an error.

All Extella tools are exposed, including ones that delete. You can switch off the ones you don't need in MCP Toolkit.

## 6. Undo

```bash
docker mcp server disable extella
docker mcp catalog reset
cat ~/mcp-servers-before.txt   # enable these again: docker mcp server enable <name>
```

## Tested

On 18.12.2026, Docker Desktop with MCP Toolkit on macOS: the entry passed Docker's validation, MCP Toolkit listed 48 Extella tools, `list_profiles` returned real account data, and a wrong token returned an error.
