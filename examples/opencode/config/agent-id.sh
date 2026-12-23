#!/bin/sh
# Prints the Extella agent id for your token. Never prints the token.
# Token: EXTELLA_API_TOKEN, or the file in EXTELLA_API_TOKEN_FILE, or ~/.extella/agent.token.
T="${EXTELLA_API_TOKEN:-$(cat "${EXTELLA_API_TOKEN_FILE:-$HOME/.extella/agent.token}" 2>/dev/null)}"
[ -n "$T" ] || { echo "No Extella token found" >&2; exit 1; }
curl -s -X POST https://api.extella.ai/api/token/validate \
  -H "Content-Type: application/json" -H "X-Auth-Token: $T" -H "X-Profile-Id: default" \
  --data "{\"token\":\"$T\"}" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["agent_id"]) if d.get("valid") else sys.exit("Extella did not accept the token")'
