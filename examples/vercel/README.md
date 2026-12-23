# extella-ai-sdk

Extella is an extensible software environment that connects AI models, software tools and devices into working systems.

Extella tools for the [Vercel AI SDK](https://ai-sdk.dev). Your agent finds a saved program (an Extella expert) and runs it, or writes one small Python function once and saves it. From then on the program applies the rules exactly on every run, so even a small model like Qwen 3.5 9B gets the same answer every time.

```bash
npm install extella-ai-sdk
```

```ts
import { generateText, stepCountIs } from "ai";
import { extellaTools } from "extella-ai-sdk";

const { text } = await generateText({
  model: "qwen/qwen3.5-9b",
  tools: extellaTools(), // reads EXTELLA_API_TOKEN
  prompt: "Check order o1 against our approval rules.",
  stopWhen: stepCountIs(5),
});
```

## Tools

- `extellaSearch`: find saved programs for a task. Its description tells the model to look here first.
- `extellaGet`: read one program's description, parameters and code.
- `extellaRun`: run a program with parameters; the program computes the answer.
- `extellaSave`: save a new program. Needs approval by default (`needsApproval`); set `approveSave: false` to turn that off.

## Token

Create an **agent token** in the Extella app (Library > System > Tokens) and set `EXTELLA_API_TOKEN`, or pass `apiKey`. Use an agent token, not the account token: with an account token Extella Desktop asks to allow every run.

Options: `apiKey`, `baseURL` (default `https://api.extella.ai`), `profileId` (default `default`), `agentId`, `maxResultChars` (default 6000), `approveSave` (default true).

MIT. [extella.ai](https://extella.ai)
