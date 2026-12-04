// SPDX-License-Identifier: Apache-2.0
/**
 * One-command launcher for any city stack (Python GENIE.AI OPEA + Shared Bun BFF + Vite Vue 3 SPA).
 * Usage: bun scripts/start-city.ts <pristina|rivne|skopje>
 */
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const city = Bun.argv[2];

if (!city || !["pristina", "rivne", "skopje"].includes(city)) {
  console.error("Usage: bun scripts/start-city.ts <pristina|rivne|skopje>");
  process.exit(1);
}

const manifestPath = join(ROOT, "projects", city, "city.manifest.json");
if (!existsSync(manifestPath)) {
  console.error(`City manifest not found: ${manifestPath}`);
  process.exit(1);
}

const manifest = loadCityManifest(manifestPath);
const { opea, bff, frontend } = manifest.ports;

console.log(`Starting ${manifest.display_name} (${city})`);
console.log(`  OPEA FastAPI : http://127.0.0.1:${opea}`);
console.log(`  Shared BFF   : http://127.0.0.1:${bff}`);
console.log(`  Vue 3 Web UI : http://127.0.0.1:${frontend}`);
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
    ["bun", "run", "--cwd", join(ROOT, "projects", city, "frontend"), "dev", "--", "--port", String(frontend)],
    { cwd: ROOT, env: devEnv, stdout: "inherit", stderr: "inherit" },
  ),
];

function shutdown() {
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

await Promise.race(procs.map((p) => p.exited));
shutdown();
