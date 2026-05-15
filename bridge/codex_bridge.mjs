// codex_bridge.mjs — minimal HTTP bridge to `codex app-server`.
// Run with: node codex_bridge.mjs
// Then POST { systemPrompt, dataBlock } to http://localhost:8787/explain
// to get { narrative } back.

import { spawn } from "node:child_process";
import { createServer } from "node:http";
import readline from "node:readline";

const PORT = 8787;
const MODEL = process.env.CODEX_MODEL || "gpt-5.3-codex";

// -- Spawn codex app-server --
const codex = spawn("codex", ["app-server"], { stdio: ["pipe", "pipe", "inherit"] });
codex.on("exit", code => {
  console.error(`codex app-server exited with code ${code}`);
  process.exit(1);
});

const rl = readline.createInterface({ input: codex.stdout });

let nextId = 1;
const pending = new Map();           // jsonrpc id -> {resolve, reject}
const turnAccum = new Map();         // turnId -> { text, resolve, reject }

function send(obj) {
  codex.stdin.write(JSON.stringify(obj) + "\n");
}
function rpc(method, params) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    send({ jsonrpc: "2.0", id, method, params });
  });
}
function notify(method, params) {
  send({ jsonrpc: "2.0", method, params });
}

const DEBUG = process.env.BRIDGE_DEBUG === "1";

rl.on("line", line => {
  let msg;
  try { msg = JSON.parse(line); } catch { return; }
  if (DEBUG) console.error("<<", JSON.stringify(msg).slice(0, 300));

  // Response to a request we sent
  if (msg.id != null && pending.has(msg.id)) {
    const p = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) p.reject(new Error(msg.error.message || JSON.stringify(msg.error)));
    else p.resolve(msg.result);
    return;
  }

  // Server notifications we care about
  if (msg.method === "item/completed") {
    const { turnId, item } = msg.params || {};
    if (item?.type === "agentMessage" && typeof item.text === "string") {
      const slot = turnAccum.get(turnId);
      if (slot) slot.text += item.text;
    }
    return;
  }
  if (msg.method === "turn/completed") {
    const turnId = msg.params?.turn?.id || msg.params?.turnId;
    const slot = turnAccum.get(turnId);
    if (slot) {
      slot.resolve(slot.text || "");
      turnAccum.delete(turnId);
    }
    return;
  }
  if (msg.method === "error" || msg.method === "thread/realtime/error") {
    // Surface unhandled errors and fail any in-flight turn
    console.error("codex error notification:", JSON.stringify(msg.params));
    const tid = msg.params?.turnId;
    if (tid && turnAccum.has(tid)) {
      const slot = turnAccum.get(tid);
      turnAccum.delete(tid);
      slot.reject(new Error(msg.params?.error?.message || "codex error"));
    }
  }
});

// -- Handshake --
console.log("Bridge starting — initializing codex…");
await rpc("initialize", {
  clientInfo: { name: "scorecard_bridge", title: "Scorecard Bridge", version: "0.1.0" },
});
notify("initialized", {});
console.log("Codex initialized. Ready.");

// -- HTTP server --
const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

function readBody(req) {
  return new Promise((resolve, reject) => {
    let buf = "";
    req.on("data", c => (buf += c));
    req.on("end", () => resolve(buf));
    req.on("error", reject);
  });
}

async function explain(systemPrompt, dataBlock) {
  // New ephemeral thread per request — no state carry-over.
  const startRes = await rpc("thread/start", {
    model: MODEL,
    developerInstructions: systemPrompt,
    ephemeral: true,
    sandbox: "read-only",
    approvalPolicy: "never",
  });
  const threadId = startRes?.thread?.id || startRes?.threadId || startRes?.id;
  if (!threadId) throw new Error("thread/start: no thread id in response: " + JSON.stringify(startRes));

  const turnRes = await rpc("turn/start", {
    threadId,
    input: [{ type: "text", text: dataBlock }],
  });
  const turnId = turnRes?.turn?.id || turnRes?.turnId || turnRes?.id;
  if (!turnId) throw new Error("turn/start: no turn id in response: " + JSON.stringify(turnRes));

  return await new Promise((resolve, reject) => {
    turnAccum.set(turnId, { text: "", resolve, reject });
    setTimeout(() => {
      if (turnAccum.has(turnId)) {
        turnAccum.delete(turnId);
        reject(new Error("Timed out waiting for turn/completed"));
      }
    }, 120000);
  });
}

createServer(async (req, res) => {
  if (req.method === "OPTIONS") {
    res.writeHead(204, corsHeaders);
    res.end();
    return;
  }
  if (req.method !== "POST" || req.url !== "/explain") {
    res.writeHead(404, corsHeaders);
    res.end();
    return;
  }
  try {
    const body = await readBody(req);
    const { systemPrompt, dataBlock } = JSON.parse(body || "{}");
    if (!systemPrompt || !dataBlock) throw new Error("missing systemPrompt or dataBlock");
    const narrative = await explain(systemPrompt, dataBlock);
    res.writeHead(200, { ...corsHeaders, "Content-Type": "application/json" });
    res.end(JSON.stringify({ narrative }));
  } catch (e) {
    console.error("explain error:", e);
    res.writeHead(500, { ...corsHeaders, "Content-Type": "application/json" });
    res.end(JSON.stringify({ error: String(e?.message || e) }));
  }
}).listen(PORT, () => {
  console.log(`Bridge listening on http://localhost:${PORT}/explain`);
});
