# Codex Bridge — local LLM proxy for the Compare tab

The `Compare` tab in `scorecard.html` calls Codex (OpenAI) to generate a 3-5 sentence merchant-friendly narrative explaining a pairwise rank gap or a single-product trajectory. Browsers can't talk JSON-RPC to `codex app-server` directly, so a tiny Node bridge sits in between.

## Prerequisites

- **Node.js** ≥ 18 (built-in only, no npm deps).
- **Codex CLI** installed and logged in:
  ```sh
  npm install -g @openai/codex
  codex login        # opens browser; choose ChatGPT account or paste API key
  ```
- A model that's available to your Codex account. Defaults to `gpt-5.3-codex` (the current Codex CLI default). Override via `CODEX_MODEL=...`.

## Run

```sh
cd ~/Desktop
node codex_bridge.mjs
```

You'll see:
```
Bridge starting — initializing codex…
Codex initialized. Ready.
Bridge listening on http://localhost:8787/explain
```

Leave it running. Open `scorecard.html`, switch to the **Compare** tab, pick two products, click **Generate**.

## Stop

`Ctrl+C` in the terminal. Cleans up both the bridge and the spawned `codex app-server` child.

## Verify by hand

```sh
curl -s -X POST http://localhost:8787/explain \
  -H "Content-Type: application/json" \
  -d '{"systemPrompt":"Reply with only the word OK.","dataBlock":"hi"}'
```
Returns `{"narrative":"OK"}` (or close to it).

## Troubleshooting

- **"codex error notification: ... model is not supported"** — your Codex login (ChatGPT account) doesn't allow the model. Override:
  ```sh
  CODEX_MODEL=gpt-5.3-codex node codex_bridge.mjs
  ```
- **CORS error in browser console** — the bridge sets `Access-Control-Allow-Origin: *` for all responses; if you still hit issues, make sure the page is opened from `file://` or `http://localhost:*`, not a different host.
- **Hangs on Generate** — turn on debug logs to see what Codex is sending:
  ```sh
  BRIDGE_DEBUG=1 node codex_bridge.mjs
  ```

## What it does internally

1. Spawns `codex app-server` as a subprocess (stdio JSON-RPC 2.0).
2. Sends `initialize` + `initialized`.
3. On each `POST /explain`:
   - `thread/start` with `developerInstructions=systemPrompt`, `ephemeral: true`, `sandbox: read-only`, `approvalPolicy: never`.
   - `turn/start` with `input=[{type:"text", text: dataBlock}]`.
   - Listens for `item/completed` notifications where `item.type === "agentMessage"`, accumulates `item.text`.
   - Resolves on `turn/completed`.
4. Returns `{narrative}` to the browser.

One bridge process can serve many requests; each request gets its own thread, so there's no cross-talk.
