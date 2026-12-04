// SPDX-License-Identifier: Apache-2.0
/**
 * Live Reference Slice Smoke Test (Sol's Frontier 1 prerequisite before dispatching city workers).
 * Starts a REAL Python FastAPI GENIE.AI OPEA server + REAL Bun BFF server on ephemeral ports,
 * exercises 401 auth rejection, dev JWT mint, ingest -> SSE chat -> clickable citation -> retract,
 * verifies W3C traceparent spans, and cleanly terminates both servers.
 */
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import type { CityManifest } from "../packages/genie-bff/src/manifest.ts";
import { startBffServer } from "../packages/genie-bff/src/server.ts";

const ROOT = resolve(import.meta.dir, "..");
const OPEA_PORT = 18199;
const BFF_PORT = 13199;

const tmp = mkdtempSync(join(tmpdir(), "genie-ref-slice-"));
const pyScript = join(tmp, "ref_app.py");
writeFileSync(
  pyScript,
  `
from fastapi import APIRouter, Request
from genie_overlay import SQLiteHybridStore, create_genie_app

store = SQLiteHybridStore(":memory:")
domain = APIRouter()

@domain.get("/ping")
def ping(request: Request):
    actor = app.state.validator.authenticate_request(request)
    return {"ok": True, "actor": actor.sub, "roles": sorted(actor.roles)}

app = create_genie_app(
    city_id="reference",
    title="GENIE.AI Reference Slice",
    store=store,
    domain_router=domain,
    allow_anonymous_chat=False,
)
`,
  "utf8",
);

const manifest: CityManifest = {
  city_id: "reference",
  display_name: "GENIE.AI Reference Slice",
  subtitle: "Shared OPEA + BFF contract verification",
  access_mode: "staff_only",
  supported_languages: ["en", "sq", "sr", "uk", "mk"],
  default_language: "en",
  ports: { opea: OPEA_PORT, bff: BFF_PORT, frontend: 5199 },
  okf: { mode: "hybrid", default_graph: "GRAPH", authorized_graphs: ["OKF_ref_v1"] },
  roles: [
    { id: "planner", label: "Planner", description: "Test planner", can_write: true },
    { id: "dataprep_admin", label: "Dataprep Admin", description: "Test dataprep admin", can_write: true },
  ],
  disclaimers: { banner: "Reference slice verification." },
  feature_flags: {},
};

const opeaProc = Bun.spawn(
  ["uv", "run", "uvicorn", "ref_app:app", "--app-dir", tmp, "--host", "127.0.0.1", "--port", String(OPEA_PORT)],
  { cwd: ROOT, env: { ...process.env, GENIE_AUTH_MODE: "dev" }, stdout: "pipe", stderr: "pipe" },
);

const bffServer = startBffServer(manifest, {
  hostname: "127.0.0.1",
  port: BFF_PORT,
  opeaUrl: `http://127.0.0.1:${OPEA_PORT}`,
  authMode: "dev",
});

async function waitForHealth(url: string, timeoutMs = 15000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
    } catch {
      // retry
    }
    await Bun.sleep(150);
  }
  throw new Error(`Timed out waiting for ${url}`);
}

try {
  await waitForHealth(`http://127.0.0.1:${OPEA_PORT}/health`);
  const base = `http://127.0.0.1:${BFF_PORT}`;

  // 1. Health through BFF shows upstream OPEA alive.
  const health = (await (await fetch(`${base}/api/health`)).json()) as {
    status: string;
    upstream: { status: string };
  };
  if (health.status !== "ok" || health.upstream.status !== "ok") {
    throw new Error(`Unexpected health payload: ${JSON.stringify(health)}`);
  }

  // 2. Unauthenticated chat fails with 401.
  const unauth = await fetch(`${base}/api/chat`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ messages: "hello" }),
  });
  if (unauth.status !== 401) throw new Error(`Expected 401, got ${unauth.status}`);

  // 3. Mint dev JWT for planner role.
  const tokResp = (await (
    await fetch(`${base}/api/dev/token`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        sub: "ref-planner",
        name: "Reference Planner",
        roles: ["planner", "dataprep_admin"],
      }),
    })
  ).json()) as { access_token: string };
  const authHeaders = {
    Authorization: `Bearer ${tokResp.access_token}`,
    "content-type": "application/json",
    traceparent: "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01",
  };

  // 4. Authenticated typed domain endpoint.
  const ping = (await (await fetch(`${base}/api/domain/reference/ping`, { headers: authHeaders })).json()) as {
    ok: boolean;
    actor: string;
  };
  if (!ping.ok || ping.actor !== "ref-planner") throw new Error(`Domain ping failed: ${JSON.stringify(ping)}`);

  // 5. Ingest -> SSE Chat -> Clickable Citation -> Retract.
  const ing = await fetch(`${base}/api/dataprep/ingest_document`, {
    method: "POST",
    headers: authHeaders,
    body: JSON.stringify({
      document_id: "ref-doc-1",
      document_name: "Municipal Mobility Charter",
      content: "Route 4 peak headway target is 10 minutes across central corridors.",
      categoryLabels: ["routes"],
    }),
  });
  if (!ing.ok) throw new Error(`Ingest failed: ${ing.status} ${await ing.text()}`);

  const chat = await fetch(`${base}/api/chat`, {
    method: "POST",
    headers: authHeaders,
    body: JSON.stringify({ messages: "What is Route 4 peak headway target?", stream: true, language: "en" }),
  });
  const sseText = await chat.text();
  if (!sseText.includes("data: [DONE]") || !sseText.includes('"document_id": "ref-doc-1"')) {
    throw new Error(`SSE chat missing citation or DONE frame:\n${sseText}`);
  }

  const src = (await (
    await fetch(`${base}/api/documents/ref-doc-1/source`, { headers: authHeaders })
  ).json()) as { document_id: string; chunks: Array<{ locator: string }> };
  if (src.document_id !== "ref-doc-1" || src.chunks.length === 0) {
    throw new Error(`Clickable source endpoint failed: ${JSON.stringify(src)}`);
  }

  const ret = await fetch(`${base}/api/dataprep/retract_file`, {
    method: "POST",
    headers: authHeaders,
    body: JSON.stringify({ file_id: "ref-doc-1" }),
  });
  if (!ret.ok) throw new Error(`Retract failed: ${ret.status}`);

  const afterRetract = (await (
    await fetch(`${base}/api/chat`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify({ messages: "What is Route 4 peak headway target?", stream: false, language: "en" }),
    })
  ).json()) as { metadata: { is_grounded: boolean } };
  if (afterRetract.metadata.is_grounded !== false) {
    throw new Error("Expected abstention after retracting the only source document");
  }

  const traces = (await (
    await fetch(`${base}/api/traces?trace_id=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`, { headers: authHeaders })
  ).json()) as { spans: Array<{ name: string }> };
  const names = new Set(traces.spans.map((s) => s.name));
  if (!names.has("chatqna.orchestrate") || !names.has("dataprep.ingest") || !names.has("dataprep.retract")) {
    throw new Error(`Missing expected OTel spans: ${[...names].join(", ")}`);
  }

  console.log("REFERENCE SLICE LIVE SMOKE PASSED: auth, domain route, ingest -> SSE cite -> source viewer -> retract -> traceparent verified.");
} finally {
  bffServer.stop(true);
  opeaProc.kill();
  await opeaProc.exited;
  rmSync(tmp, { recursive: true, force: true });
}
