// Plain logic with no OpenCode imports, so it can be tested on its own.
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

export const SERVER = "extella";

export interface Settings {
  token: string;
  agentId: string;
  profileId: string;
  mcpUrl: string;
  device: string;
  showDestructive: boolean;
  hint: boolean;
}

type Options = Record<string, unknown>;
const str = (v: unknown) => (typeof v === "string" ? v.trim() : "");

function readToken(path: string, home: string): string {
  const p = path.startsWith("~/") ? join(home, path.slice(2)) : path;
  try {
    return readFileSync(p, "utf8").trim();
  } catch {
    return "";
  }
}

/** Token: plugin option `token`, EXTELLA_API_TOKEN, the file in `tokenFile` or EXTELLA_API_TOKEN_FILE,
 *  then ~/.extella/agent.token, then ~/.extella/api_token.txt. */
export function readSettings(options: Options = {}, env: NodeJS.ProcessEnv = process.env, home = env.HOME || homedir()): Settings {
  let token = str(options.token) || str(env.EXTELLA_API_TOKEN);
  const file = str(options.tokenFile) || str(env.EXTELLA_API_TOKEN_FILE);
  if (!token && file) token = readToken(file, home);
  if (!token) token = readToken("~/.extella/agent.token", home) || readToken("~/.extella/api_token.txt", home);
  return {
    token,
    agentId: str(options.agentId) || str(env.EXTELLA_AGENT_ID),
    profileId: str(options.profileId) || str(env.EXTELLA_PROFILE_ID) || "default",
    mcpUrl: str(options.mcpUrl) || str(env.EXTELLA_MCP_URL) || "https://api.extella.ai/mcp/",
    device: str(options.device) || str(env.EXTELLA_DEVICE),
    showDestructive: options.showDestructive === true || env.EXTELLA_SHOW_DESTRUCTIVE === "1",
    hint: options.hint !== false,
  };
}

export class SetupError extends Error {}

export function checkUrl(mcpUrl: string, env: NodeJS.ProcessEnv = process.env): void {
  let u: URL;
  try {
    u = new URL(mcpUrl);
  } catch {
    throw new SetupError(`Extella MCP URL is not a valid address: ${mcpUrl}`);
  }
  const local = u.hostname === "127.0.0.1" || u.hostname === "localhost";
  if (u.protocol !== "https:" && !(local && env.EXTELLA_ALLOW_LOCAL_HTTP === "1")) {
    throw new SetupError("The Extella MCP URL must start with https://");
  }
}

export function apiBase(mcpUrl: string): string {
  const u = new URL(mcpUrl);
  return `${u.protocol}//${u.host}`;
}

/** Asks Extella which agent the token belongs to. */
export async function resolveAgentId(s: Settings, fetchImpl: typeof fetch = fetch): Promise<string> {
  if (s.agentId) return s.agentId;
  if (!s.token) {
    throw new SetupError(
      "No Extella token. Put an Extella agent token in EXTELLA_API_TOKEN or ~/.extella/agent.token (Extella app: Library > System > Tokens, an agent token, not the account token), then restart OpenCode.",
    );
  }
  let data: { valid?: boolean; agent_id?: string } = {};
  try {
    const res = await fetchImpl(`${apiBase(s.mcpUrl)}/api/token/validate`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Auth-Token": s.token, "X-Profile-Id": s.profileId },
      body: JSON.stringify({ token: s.token }),
      signal: AbortSignal.timeout(15_000),
    });
    if (res.ok) data = (await res.json()) as typeof data;
  } catch (err) {
    throw new SetupError(`Could not reach Extella at ${apiBase(s.mcpUrl)}: ${(err as Error).message}`);
  }
  if (!data.valid || !data.agent_id) {
    throw new SetupError(
      "Extella did not accept the token. Create an agent token (not the account token) in the Extella app: Library > System > Tokens, then restart OpenCode.",
    );
  }
  return data.agent_id;
}

/** The remote MCP entry OpenCode connects to. codemode is off so the model sees Extella's tools by name. */
export function serverConfig(s: Settings, agentId: string) {
  return {
    type: "remote" as const,
    url: s.mcpUrl,
    oauth: false as const,
    codemode: false,
    headers: { "X-Auth-Token": s.token, "X-Profile-Id": s.profileId, "X-Agent-Id": agentId },
  };
}

/** create_agent and anything that deletes or removes data. Works on raw names and on OpenCode's extella_<tool> names. */
export function isDestructiveTool(name: string): boolean {
  let n = name.toLowerCase();
  if (n.startsWith(`${SERVER}_`)) n = n.slice(SERVER.length + 1);
  else if (n.includes(".")) n = n.slice(n.lastIndexOf(".") + 1);
  return n === "create_agent" || n.startsWith("delete_") || n.startsWith("remove_");
}

export function isExtellaTool(name: string): boolean {
  return name.toLowerCase().startsWith(`${SERVER}_`);
}

export function hintText(s: Settings): string {
  const device = s.device
    ? `When you run an expert, run it on device ${s.device}.`
    : "If Extella's device list comes back empty, that is normal for an agent token: run the expert without choosing a device and Extella picks the one this agent may use.";
  return [
    "Extella is connected (tools named extella_*). Extella keeps saved programs, called experts, that apply rules exactly, every time.",
    "Before you calculate, check, reconcile or apply business rules yourself, search Extella for an existing expert that does it and run that expert.",
    "Only if none fits, write one small Python function, save it as an expert, then run it. Do not create agents and do not delete anything in Extella.",
    device,
  ].join(" ");
}

export function setupProblemText(message: string): string {
  return `Extella is installed in OpenCode but not connected: ${message} If the user asks about Extella, tell them this.`;
}
