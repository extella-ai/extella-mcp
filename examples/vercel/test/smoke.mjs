// Runs the tools against a local fake Extella, then once inside generateText with a mock model.
import http from "node:http";
import { generateText, stepCountIs } from "ai";
import { MockLanguageModelV4 } from "ai/test";
import { extellaTools, kwargsFromCode } from "../dist/index.js";

const TOKEN = "test-token-123", AGENT = "agent_abc"; const seen = [];
const srv = http.createServer(async (req, res) => {
  let b = ""; for await (const c of req) b += c; const body = b ? JSON.parse(b) : {};
  seen.push({ url: req.url, h: req.headers, body });
  const send = (code, o) => { res.writeHead(code, { "content-type": "application/json" }); res.end(JSON.stringify(o)); };
  if (req.headers["x-auth-token"] !== TOKEN) return send(401, { error: "bad" });
  if (req.url === "/api/token/validate") return send(200, { valid: true, agent_id: AGENT });
  if (req.headers["x-agent-id"] !== AGENT) return send(500, { error: "Failed to resolve dependency 'token'" });
  if (req.url === "/api/blocks/search") return send(200, { matches: [{ name: "order_check", description: "Checks an order", kwargs: { order: {} }, code: "SECRET" }] });
  if (req.url === "/api/expert/get") return body.name === "order_check" ? send(200, { expert_code: "def order_check(order: dict = {}) -> dict: ...", expert_params: { order: {} } }) : send(404, { error: "Expert not found" });
  if (req.url === "/api/expert/run") return body.expert_name === "broken" ? send(200, { status: "success", execution_log: "Traceback ValueError" }) : send(200, { status: "success", result: { total: 250000, route: "wait_for_manager" } });
  if (req.url === "/api/expert/save") return send(200, { status: "success" });
  send(404, {});
});
await new Promise((r) => srv.listen(0, "127.0.0.1", r));
const baseURL = `http://127.0.0.1:${srv.address().port}`;
let fails = 0; const check = (n, ok, x = "") => { console.log(`${ok ? "PASS" : "FAIL"} ${n} ${ok ? "" : x}`); if (!ok) fails++; };
const ctx = { toolCallId: "1", messages: [] };

delete process.env.EXTELLA_API_TOKEN;
check("no token explained", (await extellaTools({ baseURL }).extellaSearch.execute({ query: "x" }, ctx)).includes("isn't set up"));
const t = extellaTools({ apiKey: TOKEN, baseURL });
const s = await t.extellaSearch.execute({ query: "check order" }, ctx);
check("search", s.includes("order_check") && !s.includes("SECRET"), s);
check("headers", seen.at(-1).h["x-agent-id"] === AGENT && seen.at(-1).h["x-profile-id"] === "default");
check("get", (await t.extellaGet.execute({ name: "order_check" }, ctx)).includes("def order_check"));
check("get missing", (await t.extellaGet.execute({ name: "nope" }, ctx)).includes("No Extella program named nope"));
check("run", (await t.extellaRun.execute({ name: "order_check", params: { order: {} } }, ctx)).includes("wait_for_manager"));
check("run broken", (await t.extellaRun.execute({ name: "broken", params: {} }, ctx)).includes('"ok": false'));
check("save needs approval by default", t.extellaSave.needsApproval === true);
const code = "def add(a: int = 0, b: int = 0) -> dict:\n    return {'sum': a + b}";
check("save", (await t.extellaSave.execute({ name: "add", code, description: "Adds" }, ctx)).includes("Saved add"));
const sv = seen.filter((x) => x.url === "/api/expert/save").at(-1).body;
check("save body", JSON.stringify(sv.kwargs) === '{"a":0,"b":0}' && sv.code.startsWith('$extens("include.py")'));
check("kwargs parser", JSON.stringify(kwargsFromCode("def f(x: str = 'a,b', y: list = [1, 2], z = None):", "f")) === '{"x":"a,b","y":[1,2],"z":null}');
check("wrong token", (await extellaTools({ apiKey: "bad", baseURL }).extellaSearch.execute({ query: "x" }, ctx)).includes("refused"));

// Inside generateText: model calls extellaRun, then answers.
let call = 0;
const model = new MockLanguageModelV4({
  doGenerate: async () => {
    call++;
    const usage = { inputTokens: { total: 1, noCache: 1, cacheRead: 0, cacheWrite: 0 }, outputTokens: { total: 1, text: 1, reasoning: 0 } };
    if (call === 1) return { content: [{ type: "tool-call", toolCallId: "c1", toolName: "extellaRun", input: JSON.stringify({ name: "order_check", params: { order: { id: "o1" } } }) }], finishReason: { unified: "tool-calls", raw: undefined }, usage, warnings: [] };
    return { content: [{ type: "text", text: "Route: wait_for_manager" }], finishReason: { unified: "stop", raw: undefined }, usage, warnings: [] };
  },
});
const out = await generateText({ model, tools: t, prompt: "Check order o1", stopWhen: stepCountIs(3) });
const tr = out.steps.flatMap((st) => st.toolResults ?? []);
check("works in generateText", tr.length === 1 && String(tr[0].output).includes("wait_for_manager") && out.text.includes("wait_for_manager"), JSON.stringify(out.steps.map(s=>s.content)).slice(0,400));

srv.close();
console.log(fails ? `${fails} FAILED` : "ALL PASSED"); process.exit(fails ? 1 : 0);
