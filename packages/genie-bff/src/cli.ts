// SPDX-License-Identifier: Apache-2.0
import { loadCityManifest } from "./manifest.ts";
import { startBffServer } from "./server.ts";

const args = Bun.argv.slice(2);
const manifestIdx = args.indexOf("--manifest");
const manifestPath = manifestIdx >= 0 ? args[manifestIdx + 1] : process.env.CITY_MANIFEST_PATH;

if (!manifestPath) {
  console.error("Usage: bun packages/genie-bff/src/cli.ts --manifest <path-to-city.manifest.json>");
  process.exit(1);
}

const manifest = loadCityManifest(manifestPath);
const server = startBffServer(manifest);
console.log(`[genie-bff] ${manifest.display_name} (${manifest.city_id}) listening on http://${server.hostname}:${server.port}`);
