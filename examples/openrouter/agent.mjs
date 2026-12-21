// Extella + OpenRouter Agent SDK.
// Any OpenRouter model with tool calling gets Extella's remote MCP server and runs
// checked Extella programs (experts) instead of redoing the logic.
//
//   OPENROUTER_API_KEY=... EXTELLA_API_TOKEN=... node agent.mjs "Reconcile the fund in /path/to/fund"
//
// Keys are read from the environment (or the files in OPENROUTER_API_KEY_FILE /
// EXTELLA_API_TOKEN_FILE) and never printed.

import { readFileSync } from 'node:fs';
import { OpenRouter } from '@openrouter/agent';
import { callModel } from '@openrouter/agent/call-model';
import { stepCountIs } from '@openrouter/agent/stop-conditions';
import { createMCPTools } from '@openrouter/mcp';

const EXTELLA_API = process.env.EXTELLA_API_URL || 'https://api.extella.ai';
const MODEL = process.env.MODEL || 'qwen/qwen3.5-9b';

function secret(name) {
  const file = process.env[`${name}_FILE`];
  const value = file ? readFileSync(file.replace(/^~/, process.env.HOME), 'utf8') : process.env[name] || '';
  if (!value.trim()) throw new Error(`Set ${name} or ${name}_FILE.`);
  return value.trim();
}

// The Extella token belongs to one agent; Extella tells us which.
async function extellaHeaders(token) {
  const auth = { 'X-Auth-Token': token, 'X-Profile-Id': 'default' };
  const r = await fetch(`${EXTELLA_API}/api/token/validate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...auth },
    body: JSON.stringify({ token }),
  });
  const v = r.ok ? await r.json() : {};
  if (!v.valid || !v.agent_id) {
    throw new Error('Extella says this token is not valid. Create one in the Extella app: Library > System > Tokens.');
  }
  return { ...auth, 'X-Agent-Id': v.agent_id };
}

const prompt = process.argv.slice(2).join(' ');
if (!prompt) {
  console.error('Usage: node agent.mjs "your task"');
  process.exit(1);
}

const client = new OpenRouter({
  apiKey: secret('OPENROUTER_API_KEY'),
  httpReferer: 'https://extella.ai',
  appTitle: 'Extella',
  appCategories: 'agent-framework,workflow-automation',
});

const mcp = await createMCPTools({
  url: `${EXTELLA_API}/mcp/`,
  auth: { kind: 'headers', headers: await extellaHeaders(secret('EXTELLA_API_TOKEN')) },
  // Small models choose better from a short list.
  includeTools: ['search_experts', 'get_expert', 'run_expert', 'check_task'],
  resources: false,
});

const started = Date.now();
try {
  const result = callModel(client, {
    model: MODEL,
    instructions:
      "You can use Extella. Extella programs (experts) are checked programs that run on the user's computer " +
      'and can read their files. For any task with files, folders, tables, documents or calculations, call ' +
      'search_experts first; if an expert fits, run it with run_expert instead of doing the task yourself. ' +
      'Then answer in plain words.',
    input: prompt,
    tools: mcp.tools,
    stopWhen: stepCountIs(8),
  });
  console.log(await result.getText());
  const usage = await result.getUsage?.();
  console.error(`\n[${MODEL}, ${Math.round((Date.now() - started) / 1000)} s${usage ? `, ${usage.totalTokens} tokens` : ''}]`);
} finally {
  await mcp.close();
}
