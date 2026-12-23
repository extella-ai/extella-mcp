// Real run on your own machine: a local Ollama model with Extella tools.
// npm install @ai-sdk/openai-compatible   (once, only for this example)
// EXTELLA_API_TOKEN=... node examples/ollama.mjs "your task" [model]
import { generateText, stepCountIs } from "ai";
import { createOpenAICompatible } from "@ai-sdk/openai-compatible";
import { extellaTools } from "../dist/index.js";

const task = process.argv[2] ?? "What Extella programs do I have for checking orders?";
const modelId = process.argv[3] ?? "qwen3.5:9b";
const ollama = createOpenAICompatible({ name: "ollama", baseURL: "http://localhost:11434/v1" });

const started = Date.now();
const result = await generateText({
  model: ollama(modelId),
  tools: extellaTools({ approveSave: true }),
  system: "Before you calculate or check rules yourself, search Extella for an expert and run it.",
  prompt: task,
  stopWhen: stepCountIs(8),
});
for (const step of result.steps) {
  for (const c of step.toolCalls ?? []) console.log(`tool call: ${c.toolName} ${JSON.stringify(c.input).slice(0, 200)}`);
  for (const a of step.content ?? []) if (a.type === "tool-approval-request") console.log(`waiting for approval: ${a.toolCall?.toolName} (saving is off in this example)`);
}
console.log("\nAnswer:\n" + result.text);
console.log(`\nTokens: ${result.totalUsage?.totalTokens ?? "?"}, time: ${((Date.now() - started) / 1000).toFixed(1)} s`);
