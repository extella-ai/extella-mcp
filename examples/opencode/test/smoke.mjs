// Runs the plugin against a fake Extella and a fake OpenCode context. No OpenCode and no real Extella needed.
// Ends with ALL PASSED.
import { mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { start, TOKEN, AGENT } from "./mock-extella.mjs";
import { readSettings, isDestructiveTool } from "../dist/core.js";

let fails = 0;
const check = (n, ok, x = "") => { console.log(`${ok ? "PASS" : "FAIL"} ${n} ${ok ? "" : x}`); if (!ok) fails++; };
const { srv, port } = await start(0);
const base = { EXTELLA_MCP_URL: `http://127.0.0.1:${port}/mcp/`, EXTELLA_ALLOW_LOCAL_HTTP: "1" };

function fakeCtx(options = {}) {
  const st = { servers: new Map(), hooks: {} };
  const ctx = {
    options,
    mcp: { transform: async (cb) => { cb({ set: (n, c) => st.servers.set(n, c) }); return { dispose: async () => {} }; } },
    session: { hook: async (name, cb) => { st.hooks["session." + name] = cb; return { dispose: async () => {} }; } },
    permission: { hook: async (name, cb) => { st.hooks["permission." + name] = cb; return { dispose: async () => {} }; } },
  };
  return { ctx, st };
}
const TOOLS = ["read", "extella_run_expert", "extella_search_experts", "extella_delete_expert", "extella_remove_rule", "extella_create_agent"];
function contextEvent() {
  return { system: [], tools: Object.fromEntries(TOOLS.map((t) => [t, { description: t, input: {} }])) };
}
async function runPlugin(env, options) {
  const saved = { ...process.env };
  for (const k of ["EXTELLA_API_TOKEN", "EXTELLA_AGENT_ID", "EXTELLA_DEVICE", "EXTELLA_SHOW_DESTRUCTIVE", "EXTELLA_API_TOKEN_FILE", "HOME"]) delete process.env[k];
  Object.assign(process.env, base, env);
  const plugin = (await import(`../dist/index.js?${Math.random()}`)).default;
  const { ctx, st } = fakeCtx(options);
  await plugin.setup(ctx);
  for (const k of Object.keys(process.env)) if (!(k in saved)) delete process.env[k];
  Object.assign(process.env, saved);
  const ev = contextEvent();
  await st.hooks["session.context"]?.(ev);
  return { st, ev };
}

// 1. good token from the environment
{
  const { st, ev } = await runPlugin({ EXTELLA_API_TOKEN: TOKEN, HOME: mkdtempSync(join(tmpdir(), "h")) });
  const s = st.servers.get("extella");
  check("server added", s?.type === "remote" && s.url === base.EXTELLA_MCP_URL && s.oauth === false && s.codemode === false);
  check("agent id found from token", s?.headers["X-Agent-Id"] === AGENT && s.headers["X-Auth-Token"] === TOKEN && s.headers["X-Profile-Id"] === "default");
  const names = Object.keys(ev.tools).sort().join(",");
  check("destructive hidden from model", names === "extella_run_expert,extella_search_experts,read", names);
  const sys = ev.system.map((p) => p.text).join(" ");
  check("hint: look for an expert first", /search Extella for an existing expert/.test(sys));
  check("hint: empty device list is normal", /device list comes back empty/.test(sys));
  const p = { action: "extella_delete_kv", effect: "allow" };
  await st.hooks["permission.evaluate"](p);
  check("delete refused even if called by name", p.effect === "deny");
  const q = { action: "extella_run_expert", effect: "allow" };
  await st.hooks["permission.evaluate"](q);
  check("run_expert still allowed", q.effect === "allow");
}
// 2. token from ~/.extella/api_token.txt and a device
{
  const home = mkdtempSync(join(tmpdir(), "h"));
  mkdirSync(join(home, ".extella")); writeFileSync(join(home, ".extella", "api_token.txt"), TOKEN + "\n");
  check("token read from file", readSettings({}, {}, home).token === TOKEN);
  const h2 = mkdtempSync(join(tmpdir(), "h")); mkdirSync(join(h2, ".extella")); writeFileSync(join(h2, ".extella", "agent.token"), "from-agent-file");
  check("agent.token file read", readSettings({}, {}, h2).token === "from-agent-file");
  writeFileSync(join(h2, "t.txt"), "from-env-file");
  check("EXTELLA_API_TOKEN_FILE read", readSettings({}, { EXTELLA_API_TOKEN_FILE: "~/t.txt" }, h2).token === "from-env-file");
  const { st, ev } = await runPlugin({ HOME: home, EXTELLA_DEVICE: "mac-1" });
  check("server added with file token", st.servers.get("extella")?.headers["X-Auth-Token"] === TOKEN);
  check("hint names the device", ev.system.some((p) => p.text.includes("device mac-1")));
}
// 3. wrong token
{
  const { st, ev } = await runPlugin({ EXTELLA_API_TOKEN: "wrong", HOME: mkdtempSync(join(tmpdir(), "h")) });
  check("no server with wrong token", !st.servers.has("extella"));
  check("model told what to fix", ev.system.some((p) => /did not accept the token/.test(p.text)));
}
// 4. no token at all
{
  const { st, ev } = await runPlugin({ HOME: mkdtempSync(join(tmpdir(), "h")) });
  check("no server without token", !st.servers.has("extella"));
  check("model told token is missing", ev.system.some((p) => /No Extella token/.test(p.text)));
}
// 5. options win, show destructive on request
{
  const { st, ev } = await runPlugin({ HOME: mkdtempSync(join(tmpdir(), "h")) }, { token: TOKEN, showDestructive: true });
  check("token from plugin options", st.servers.get("extella")?.headers["X-Auth-Token"] === TOKEN);
  check("destructive shown when asked", Object.keys(ev.tools).length === TOOLS.length);
}
// 6. plain http refused outside tests
{
  const { st, ev } = await runPlugin({ EXTELLA_API_TOKEN: TOKEN, EXTELLA_ALLOW_LOCAL_HTTP: "", EXTELLA_MCP_URL: "http://example.com/mcp/", HOME: mkdtempSync(join(tmpdir(), "h")) });
  check("http refused", !st.servers.has("extella") && ev.system.some((p) => p.text.includes("https://")));
}
check("names", isDestructiveTool("extella_delete_x") && isDestructiveTool("create_agent") && !isDestructiveTool("extella_run_expert") && isDestructiveTool("extella.remove_y"));

srv.close(); srv.closeAllConnections();
console.log(fails ? `${fails} FAILED` : "ALL PASSED");
process.exit(fails ? 1 : 0);
