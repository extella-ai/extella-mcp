import { tool } from "ai";
import { z } from "zod";

export interface ExtellaToolsOptions {
  /** Extella agent token (Extella app: Library > System > Tokens). Defaults to process.env.EXTELLA_API_TOKEN. Use an agent token, not the account token. */
  apiKey?: string;
  /** Defaults to https://api.extella.ai */
  baseURL?: string;
  /** Extella profile, "default" unless you use another one. */
  profileId?: string;
  /** Skip the token check by giving the agent id the token belongs to. */
  agentId?: string;
  /** Longest result handed back to the model, in characters. Default 6000. */
  maxResultChars?: number;
  /** Ask for approval before saving a program (AI SDK needsApproval). Default true. */
  approveSave?: boolean;
  fetch?: typeof fetch;
}

const NAME = /^[A-Za-z_][A-Za-z0-9_]{0,99}$/;

function clip(v: unknown, max: number): string {
  const s = typeof v === "string" ? v : JSON.stringify(v, null, 1);
  return s.length <= max ? s : `${s.slice(0, max)}\n... [cut, ${s.length - max} more characters]`;
}

/** Reads "def name(a: int = 0, b: str = '')" into {a: 0, b: ""}. */
export function kwargsFromCode(code: string, name: string): Record<string, unknown> | null {
  const m = code.match(new RegExp(`def\\s+${name}\\s*\\(([\\s\\S]*?)\\)\\s*(->[^:]*)?:`));
  if (!m) return null;
  const out: Record<string, unknown> = {};
  let depth = 0, cur = "", quote: string | null = null;
  const parts: string[] = [];
  for (const ch of m[1]) {
    if (quote) { cur += ch; if (ch === quote) quote = null; continue; }
    if (ch === "'" || ch === '"') quote = ch;
    else if ("([{".includes(ch)) depth++;
    else if (")]}".includes(ch)) depth--;
    else if (ch === "," && depth === 0) { parts.push(cur); cur = ""; continue; }
    cur += ch;
  }
  if (cur.trim()) parts.push(cur);
  for (const raw of parts) {
    const p = raw.trim();
    if (!p) continue;
    if (p.startsWith("*")) throw new Error("Extella programs can't use *args or **kwargs; list every parameter.");
    const [left, ...rest] = p.split("=");
    const pname = left.split(":")[0].trim();
    if (!NAME.test(pname)) continue;
    const d = rest.join("=").trim();
    if (!d) out[pname] = "";
    else if (d === "None") out[pname] = null;
    else if (d === "True" || d === "False") out[pname] = d === "True";
    else {
      try { out[pname] = JSON.parse(d.replace(/'/g, '"')); } catch { out[pname] = d.replace(/^['"]|['"]$/g, ""); }
    }
  }
  return out;
}

export function extellaTools(options: ExtellaToolsOptions = {}) {
  const max = options.maxResultChars ?? 6000;
  const doFetch = options.fetch ?? fetch;
  const base = (options.baseURL ?? "https://api.extella.ai").replace(/\/+$/, "");
  const profile = options.profileId ?? "default";
  let agent: { token: string; id: string } | null = null;

  function token(): string {
    const t = (options.apiKey ?? process.env.EXTELLA_API_TOKEN ?? "").trim();
    if (!t) throw new Error("Extella isn't set up: pass apiKey or set EXTELLA_API_TOKEN (an agent token from Library > System > Tokens).");
    return t;
  }

  async function post(path: string, body: unknown, headers: Record<string, string>) {
    const res = await doFetch(base + path, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...headers },
      body: JSON.stringify(body),
    });
    const text = await res.text();
    let data: any;
    try { data = JSON.parse(text); } catch { data = { raw: text }; }
    if (res.status === 401 || res.status === 403) throw new Error("Extella refused the token.");
    if (res.status === 404) return { __notFound: true, ...data };
    if (!res.ok) throw new Error(`Extella answered ${res.status}: ${clip(data.error ?? data.message ?? data.raw ?? data, 300)}`);
    return data;
  }

  async function headers(): Promise<Record<string, string>> {
    const t = token();
    const h = { "X-Auth-Token": t, "X-Profile-Id": profile };
    if (options.agentId) return { ...h, "X-Agent-Id": options.agentId };
    if (!agent || agent.token !== t) {
      const v = await post("/api/token/validate", { token: t }, h);
      if (!v.valid || !v.agent_id) throw new Error("Extella says this token isn't valid. Create a new agent token in the Extella app.");
      agent = { token: t, id: v.agent_id };
    }
    return { ...h, "X-Agent-Id": agent.id };
  }

  const safe = async (fn: () => Promise<string>) => {
    try { return await fn(); } catch (e) { return `Extella error: ${(e as Error).message}`; }
  };

  return {
    extellaSearch: tool({
      description:
        "Find saved Extella programs (experts) for a task. Call this first whenever you are asked to calculate, check, reconcile, validate or apply business rules, before doing it yourself.",
      inputSchema: z.object({ query: z.string().describe("What the program should do, in plain words") }),
      execute: async ({ query }) => safe(async () => {
        const r = await post("/api/blocks/search", { query, limit: 10 }, await headers());
        const matches = (r.matches ?? []).map((m: any) => ({ name: m.name, description: m.description, params: m.kwargs ?? {} }));
        return matches.length ? clip({ matches }, max) : `No saved Extella programs match "${query}". You can write one with extellaSave.`;
      }),
    }),

    extellaGet: tool({
      description: "Read one saved Extella program: description, parameters and Python code.",
      inputSchema: z.object({ name: z.string().regex(NAME).describe("Program name, e.g. csv_diff") }),
      execute: async ({ name }) => safe(async () => {
        const r = await post("/api/expert/get", { name }, await headers());
        if (r.__notFound || !r.expert_code) return `No Extella program named ${name} is visible to this token's agent.`;
        return clip({ name, description: r.expert_description ?? "", params: r.expert_params ?? {}, code: r.expert_code }, max);
      }),
    }),

    extellaRun: tool({
      description: "Run a saved Extella program with parameters. The program computes the answer; report its result as it is.",
      inputSchema: z.object({
        name: z.string().regex(NAME).describe("Program name"),
        params: z.record(z.string(), z.unknown()).default({}).describe("The program's parameters"),
      }),
      execute: async ({ name, params }) => safe(async () => {
        const r = await post("/api/expert/run", { expert_name: name, params, wait: true }, await headers());
        const log = typeof r.execution_log === "string" ? r.execution_log : JSON.stringify(r.execution_log ?? "");
        const failed = r.error || (r.status && r.status !== "success") || /Error|Exception/.test(log);
        return failed
          ? clip({ ok: false, error: r.error ?? "The program reported an error.", log: clip(log, 2000) }, max)
          : clip({ ok: true, result: r.result }, max);
      }),
    }),

    extellaSave: tool({
      description:
        "Save a new Extella program once so it can be run again by name. The code is one Python function named like name, typed parameters with defaults, returning a dict, imports inside the function.",
      inputSchema: z.object({
        name: z.string().regex(NAME).describe("Program name, equal to the Python function name"),
        code: z.string().describe("Python source"),
        description: z.string().describe("What the program does, listing every parameter"),
      }),
      needsApproval: options.approveSave ?? true,
      execute: async ({ name, code, description }) => safe(async () => {
        if (!new RegExp(`def\\s+${name}\\s*\\(`).test(code)) return `The code needs a function named ${name}.`;
        const kwargs = kwargsFromCode(code, name);
        if (!kwargs) return `Couldn't read the parameters of ${name}.`;
        const src = code.trimStart().startsWith("$extens(") ? code : `$extens("include.py")\n${code.trimStart()}`;
        await post("/api/expert/save", { name, description, code: src, kwargs }, await headers());
        return `Saved ${name} to Extella. Run it with extellaRun.`;
      }),
    }),
  };
}
