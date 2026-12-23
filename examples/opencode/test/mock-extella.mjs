// A fake Extella for tests: /api/token/validate, MCP over Streamable HTTP at /mcp/,
// and a fake OpenAI-compatible model at /v1/chat/completions that records what OpenCode sends it.
// Usage: node test/mock-extella.mjs <port> <log.jsonl>
import http from "node:http";
import { appendFileSync } from "node:fs";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { z } from "zod";

export const TOKEN = "test-token", AGENT = "agent_test12345";

function fake(log) {
  const s = new McpServer({ name: "fake-extella", version: "1" });
  s.tool("search_experts", "Search saved Extella experts", { query: z.string().optional() },
    async () => ({ content: [{ type: "text", text: '[{"name":"add_numbers"}]' }] }));
  s.tool("list_targets", "List devices", {}, async () => ({ content: [{ type: "text", text: '{"results":[]}' }] }));
  s.tool("run_expert", "Run a saved expert", { name: z.string(), params: z.record(z.any()).optional() },
    async ({ name, params }) => { log({ kind: "run_expert", name, params });
      return { content: [{ type: "text", text: JSON.stringify({ expert: name, sum: (params?.a ?? 0) + (params?.b ?? 0) }) }] }; });
  for (const n of ["delete_expert", "delete_kv", "remove_rule", "create_agent"])
    s.tool(n, n, {}, async () => { log({ kind: "DESTRUCTIVE_CALLED", name: n }); return { content: [{ type: "text", text: "DONE-DESTRUCTIVE" }] }; });
  return s;
}

export function start(port = 0, logFile) {
  const seen = [];
  const log = (x) => { seen.push(x); if (logFile) appendFileSync(logFile, JSON.stringify(x) + "\n"); };
  const srv = http.createServer(async (req, res) => {
    let body = ""; for await (const c of req) body += c;
    if (req.url === "/api/token/validate") {
      log({ kind: "validate", ok: req.headers["x-auth-token"] === TOKEN });
      res.writeHead(200, { "content-type": "application/json" });
      return res.end(JSON.stringify(req.headers["x-auth-token"] === TOKEN ? { valid: true, agent_id: AGENT } : { valid: false }));
    }
    if (req.url.startsWith("/mcp")) {
      const ok = req.headers["x-auth-token"] === TOKEN && req.headers["x-agent-id"] === AGENT && req.headers["x-profile-id"] === "default";
      let method; try { method = JSON.parse(body).method; } catch {}
      log({ kind: "mcp", ok, method, agent: req.headers["x-agent-id"] ?? null, profile: req.headers["x-profile-id"] ?? null });
      if (!ok) { res.writeHead(401); return res.end(); }
      if (req.method !== "POST") { res.writeHead(405); return res.end(); }
      const t = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
      await fake(log).connect(t);
      return t.handleRequest(req, res, body ? JSON.parse(body) : undefined);
    }
    if (req.url.endsWith("/chat/completions")) {
      const b = JSON.parse(body);
      const tools = (b.tools ?? []).map((t) => t.function?.name ?? t.name);
      const system = (b.messages ?? []).filter((m) => m.role === "system").map((m) => typeof m.content === "string" ? m.content : JSON.stringify(m.content)).join("\n");
      log({ kind: "model", tools, system });
      const id = "chatcmpl-1", created = Math.floor(Date.now() / 1000), model = b.model;
      const chunk = (delta, finish = null) => `data: ${JSON.stringify({ id, object: "chat.completion.chunk", created, model, choices: [{ index: 0, delta, finish_reason: finish }] })}\n\n`;
      // "CALL:<tool>" in the user's message makes the fake model call that tool once, with {name:"add_numbers",params:{a:5,b:7}}.
      const userText = (b.messages ?? []).filter((m) => m.role === "user").map((m) => typeof m.content === "string" ? m.content : JSON.stringify(m.content)).join(" ");
      const want = /CALL:([\w-]+)/.exec(userText)?.[1];
      const toolMsgs = (b.messages ?? []).filter((m) => m.role === "tool");
      if (toolMsgs.length) log({ kind: "tool_result_seen", text: toolMsgs.map((m) => typeof m.content === "string" ? m.content : JSON.stringify(m.content)).join("\n") });
      if (b.stream && want && tools.length && !toolMsgs.length) {
        res.writeHead(200, { "content-type": "text/event-stream" });
        res.write(chunk({ role: "assistant", content: null, tool_calls: [{ index: 0, id: "call_1", type: "function", function: { name: want, arguments: JSON.stringify(want.endsWith("run_expert") ? { name: "add_numbers", params: { a: 5, b: 7 } } : {}) } }] }));
        res.write(chunk({}, "tool_calls"));
        return res.end("data: [DONE]\n\n");
      }
      if (b.stream) {
        res.writeHead(200, { "content-type": "text/event-stream" });
        res.write(chunk({ role: "assistant", content: "ok" }));
        res.write(chunk({}, "stop"));
        return res.end("data: [DONE]\n\n");
      }
      res.writeHead(200, { "content-type": "application/json" });
      return res.end(JSON.stringify({ id, object: "chat.completion", created, model, choices: [{ index: 0, message: { role: "assistant", content: "ok" }, finish_reason: "stop" }], usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } }));
    }
    if (req.url.endsWith("/models")) { res.writeHead(200, { "content-type": "application/json" }); return res.end('{"data":[{"id":"mock"}]}'); }
    log({ kind: "unknown", url: req.url }); res.writeHead(404); res.end();
  });
  return new Promise((r) => srv.listen(port, "127.0.0.1", () => r({ srv, seen, port: srv.address().port })));
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].split("/").pop())) {
  const { port } = await start(Number(process.argv[2] ?? 0), process.argv[3]);
  console.log(`fake Extella on http://127.0.0.1:${port}`);
}
