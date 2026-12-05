// SPDX-License-Identifier: Apache-2.0
/**
 * One-command launcher for any city stack (Python GENIE.AI OPEA + Shared Bun BFF + Vite Vue 3 SPA).
 * Automatically opens the Web UI in your browser once ready unless `--no-open` is passed.
 *
 * Usage:
 *   bun run pristina [--no-open]
 *   bun run rivne [--no-open]
 *   bun run skopje [--no-open]
 *   bun scripts/start-city.ts <pristina|rivne|skopje> [--no-open]
 */
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const rawArgs = Bun.argv.slice(2).filter((arg) => arg !== "--");
const noOpen =
  rawArgs.includes("--no-open") ||
  process.env.GENIE_NO_OPEN === "1" ||
  process.env.CI === "true";
const city = rawArgs.find((arg) => !arg.startsWith("-"));

if (!city || !["pristina", "rivne", "skopje"].includes(city)) {
  console.error("Usage: bun run <pristina|rivne|skopje> [--no-open]");
  console.error("   or: bun scripts/start-city.ts <pristina|rivne|skopje> [--no-open]");
  process.exit(1);
}

const manifestPath = join(ROOT, "projects", city, "city.manifest.json");
if (!existsSync(manifestPath)) {
  console.error(`City manifest not found: ${manifestPath}`);
  process.exit(1);
}

const manifest = loadCityManifest(manifestPath);
const { opea, bff, frontend } = manifest.ports;
const uiUrl = `http://127.0.0.1:${frontend}`;

console.log(`Starting ${manifest.display_name} (${city})`);
console.log(`  OPEA FastAPI : http://127.0.0.1:${opea}`);
console.log(`  Shared BFF   : http://127.0.0.1:${bff}`);
console.log(`  Vue 3 Web UI : ${uiUrl}${noOpen ? " (--no-open)" : " (auto-opening when ready)"}`);
console.log("Press Ctrl+C to stop all three processes cleanly.\n");

const devEnv = {
  ...process.env,
  GENIE_AUTH_MODE: process.env.GENIE_AUTH_MODE ?? "dev",
  BFF_HOST: process.env.BFF_HOST ?? "127.0.0.1",
};

const procs = [
  Bun.spawn(
    ["uv", "run", "uvicorn", `projects.${city}.backend.app:app`, "--host", "127.0.0.1", "--port", String(opea)],
    { cwd: ROOT, env: devEnv, stdout: "inherit", stderr: "inherit" },
  ),
  Bun.spawn(
    ["bun", "packages/genie-bff/src/cli.ts", "--manifest", manifestPath],
    { cwd: ROOT, env: devEnv, stdout: "inherit", stderr: "inherit" },
  ),
  Bun.spawn(
    [
      "bun",
      "run",
      "--cwd",
      join(ROOT, "projects", city, "frontend"),
      "dev",
      "--",
      "--host",
      "127.0.0.1",
      "--port",
      String(frontend),
    ],
    { cwd: ROOT, env: devEnv, stdout: "inherit", stderr: "inherit" },
  ),
];

let stopping = false;

function openBrowserUrl(url: string) {
  const cmd =
    process.platform === "darwin"
      ? ["open", url]
      : process.platform === "win32"
        ? ["cmd", "/c", "start", "", url]
        : ["xdg-open", url];
  try {
    Bun.spawn(cmd, { stdout: "ignore", stderr: "ignore" });
  } catch (err) {
    console.warn(`Could not auto-open browser for ${url}: ${String(err)}`);
  }
}

async function waitForReadyAndOpen() {
  const bffReadyUrl = `http://127.0.0.1:${bff}/api/manifest`;
  const opeaHealthUrl = `http://127.0.0.1:${opea}/health`;
  const deadline = Date.now() + 30_000;
  let uiReady = false;
  let bffReady = false;
  let opeaReady = false;

  while (!stopping && Date.now() < deadline) {
    if (!uiReady) {
      try {
        const res = await fetch(uiUrl, { signal: AbortSignal.timeout(1000) });
        if (res.ok) uiReady = true;
      } catch {
        // still booting
      }
    }
    if (!bffReady) {
      try {
        const res = await fetch(bffReadyUrl, { signal: AbortSignal.timeout(1000) });
        if (res.ok) bffReady = true;
      } catch {
        // still booting
      }
    }
    if (!opeaReady) {
      try {
        const res = await fetch(opeaHealthUrl, { signal: AbortSignal.timeout(1000) });
        if (res.ok) opeaReady = true;
      } catch {
        // still booting
      }
    }
    if (uiReady && bffReady && opeaReady) {
      console.log(`\nReady: ${uiUrl}`);
      if (!noOpen) {
        console.log(`Opening ${uiUrl} in your default browser...`);
        openBrowserUrl(uiUrl);
      }
      return;
    }
    await Bun.sleep(200);
  }
  if (!stopping && uiReady && !noOpen) {
    console.log(`\nOpening ${uiUrl} in your default browser...`);
    openBrowserUrl(uiUrl);
  }
}

function shutdown() {
  if (stopping) return;
  stopping = true;
  for (const p of procs) {
    try {
      p.kill();
    } catch {
      // ignore already exited
    }
  }
  process.exit(0);
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);

void waitForReadyAndOpen();

await Promise.race(procs.map((p) => p.exited));
shutdown();
