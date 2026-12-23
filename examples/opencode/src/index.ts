// OpenCode V2 plugin. Add it with: opencode plugin add opencode-extella
import { Plugin } from "@opencode/plugin";
import {
  SERVER,
  SetupError,
  checkUrl,
  hintText,
  isDestructiveTool,
  isExtellaTool,
  readSettings,
  resolveAgentId,
  serverConfig,
  setupProblemText,
} from "./core.js";

export default Plugin.define({
  id: "extella",
  async setup(ctx) {
    const s = readSettings(ctx.options as Record<string, unknown>);
    let problem = "";
    try {
      checkUrl(s.mcpUrl);
      const agentId = await resolveAgentId(s);
      const config = serverConfig(s, agentId);
      // The token stays in memory; it is not written to any config file.
      await ctx.mcp.transform((editor) => editor.set(SERVER, config));
    } catch (err) {
      problem = err instanceof SetupError ? err.message : `Could not set up Extella: ${(err as Error).message}`;
    }

    // Hide create_agent and delete_/remove_ tools from the model, and add the "look for an expert first" hint.
    await ctx.session.hook("context", (event) => {
      if (!s.showDestructive) {
        for (const name of Object.keys(event.tools)) {
          if (isExtellaTool(name) && isDestructiveTool(name)) delete event.tools[name];
        }
      }
      if (problem) event.system.push({ type: "text", text: setupProblemText(problem) });
      else if (s.hint && Object.keys(event.tools).some(isExtellaTool)) event.system.push({ type: "text", text: hintText(s) });
    });

    // Second guard: refuse a hidden tool even if a model calls it by name (for example through Code Mode).
    if (!s.showDestructive) {
      await ctx.permission.hook("evaluate", (ev) => {
        if (isExtellaTool(ev.action) && isDestructiveTool(ev.action)) {
          ev.effect = "deny";
          ev.message = "This Extella tool is turned off in the opencode-extella plugin.";
        }
      });
    }
  },
});
