// SPDX-License-Identifier: Apache-2.0
/**
 * Exports a single city use case + its exact shared dependency closure into a
 * standalone Apache-2.0 repository directory ready for submission (Official Rules §7 & §16).
 *
 * Usage: bun scripts/export-city.ts <pristina|rivne|skopje> [--out <dir>]
 */
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const args = Bun.argv.slice(2);
const city = args[0];
const outIdx = args.indexOf("--out");

if (!city || !["pristina", "rivne", "skopje"].includes(city)) {
  console.error("Usage: bun scripts/export-city.ts <pristina|rivne|skopje> [--out <dir>]");
  process.exit(1);
}

const srcCityDir = join(ROOT, "projects", city);
if (!existsSync(srcCityDir)) {
  console.error(`City directory does not exist: ${srcCityDir}`);
  process.exit(1);
}

const manifest = loadCityManifest(join(srcCityDir, "city.manifest.json"));
const outDir = outIdx >= 0 && args[outIdx + 1] ? resolve(args[outIdx + 1]!) : join(ROOT, "exports", city);

rmSync(outDir, { recursive: true, force: true });
mkdirSync(outDir, { recursive: true });

function copyFiltered(src: string, dst: string) {
  cpSync(src, dst, {
    recursive: true,
    filter: (p) => {
      const norm = p.replaceAll("\\", "/");
      return (
        !norm.includes("/node_modules") &&
        !norm.includes("/__pycache__") &&
        !norm.includes("/.pytest_cache") &&
        !norm.includes("/.venv") &&
        !norm.includes("/dist") &&
        !norm.includes("/.audit") &&
        !norm.includes("/packages/zindi-assessment/data/raw") &&
        !norm.includes("/packages/zindi-assessment/outputs")
      );
    },
  });
}

// Copy root legal, config, and CI workflow.
for (const file of [
  "LICENSE",
  "NOTICE",
  "THIRD_PARTY.md",
  ".gitignore",
  ".bun-version",
  ".python-version",
  ".oxlintrc.json",
  "tsconfig.json",
  "lefthook.yml",
]) {
  const full = join(ROOT, file);
  if (existsSync(full)) cpSync(full, join(outDir, file));
}

if (existsSync(join(ROOT, ".github/workflows/ci.yml"))) {
  mkdirSync(join(outDir, ".github/workflows"), { recursive: true });
  cpSync(join(ROOT, ".github/workflows/ci.yml"), join(outDir, ".github/workflows/ci.yml"));
}

mkdirSync(join(outDir, "scripts"), { recursive: true });
for (const scriptFile of ["start-city.ts", "audit-licenses.ts", "audit-submissions.ts"]) {
  const full = join(ROOT, "scripts", scriptFile);
  if (existsSync(full)) cpSync(full, join(outDir, "scripts", scriptFile));
}

// Copy shared dependency closure (strictly single-city: excludes the other 2 cities!).
for (const rel of [
  "packages/genie-overlay",
  "packages/genie-bff",
  "packages/genie-ui",
  "packages/zindi-assessment",
  "infra",
  `projects/${city}`,
]) {
  const full = join(ROOT, rel);
  if (existsSync(full)) copyFiltered(full, join(outDir, rel));
}

// Template compose override, .env.example, and Keycloak realm for ONLY the exported city.
const composePath = join(outDir, "infra/genie-ai/docker-compose.override.yaml");
if (existsSync(composePath)) {
  const composeTxt = readFileSync(composePath, "utf8").replaceAll("${CITY_ID:-pristina}", `\${CITY_ID:-${city}}`);
  writeFileSync(composePath, composeTxt, "utf8");
}

const envExamplePath = join(outDir, "infra/genie-ai/.env.example");
if (existsSync(envExamplePath)) {
  const envTxt = readFileSync(envExamplePath, "utf8").replace(/^CITY_ID=.*$/m, `CITY_ID=${city}`);
  writeFileSync(envExamplePath, envTxt, "utf8");
}

const realmPath = join(outDir, "infra/keycloak/realm-cities-template.json");
if (existsSync(realmPath)) {
  const realm = JSON.parse(readFileSync(realmPath, "utf8")) as {
    displayName?: string;
    roles?: { realm?: Array<{ name: string; description: string }> };
    clients?: Array<{
      clientId?: string;
      redirectUris?: string[];
      webOrigins?: string[];
      protocolMappers?: Array<Record<string, unknown>>;
    }>;
  };
  const allowedRoleNames = new Set([...manifest.roles.map((r) => r.id), "dataprep_admin"]);
  realm.displayName = `${manifest.display_name} (GENIE.AI)`;
  if (realm.roles?.realm) {
    realm.roles.realm = realm.roles.realm.filter((r) => allowedRoleNames.has(r.name));
  }
  const hardcodedScopeMapper = {
    name: `city-scope-${city}`,
    protocol: "openid-connect",
    protocolMapper: "oidc-hardcoded-claim-mapper",
    consentRequired: false,
    config: {
      "claim.name": "city_scope",
      "claim.value": city,
      "jsonType.label": "String",
      "id.token.claim": "true",
      "access.token.claim": "true",
      "userinfo.token.claim": "true",
    },
  };
  if (realm.clients) {
    for (const client of realm.clients) {
      if (client.clientId === "gov-chat-frontend") {
        client.redirectUris = [`http://localhost:${manifest.ports.frontend}/*`];
        client.webOrigins = [`http://localhost:${manifest.ports.frontend}`];
      }
      // Emit city_scope automatically on all tokens issued by this single-city realm.
      client.protocolMappers = [hardcodedScopeMapper];
    }
  }
  writeFileSync(realmPath, JSON.stringify(realm, null, 2) + "\n", "utf8");
}

// Generate single-city root package.json referencing ONLY this city.
const rootPkg = JSON.parse(readFileSync(join(ROOT, "package.json"), "utf8")) as Record<string, unknown>;
const exportedPkg = {
  ...rootPkg,
  name: `genai-for-good-${city}`,
  workspaces: ["packages/genie-bff", "packages/genie-ui", `projects/${city}/frontend`],
  scripts: {
    typecheck: "bun check",
    lint: "bunx oxlint .",
    "lint:py": `uv run ruff check packages projects/${city} infra`,
    test: "bun test packages",
    "test:py": `uv run pytest -q packages projects/${city}`,
    "audit:licenses": "bun scripts/audit-licenses.ts",
    "audit:submissions": `bun scripts/audit-submissions.ts --city ${city}`,
    "start:opea": `GENIE_AUTH_MODE=dev uv run uvicorn projects.${city}.backend.app:app --host 127.0.0.1 --port ${manifest.ports.opea}`,
    "start:bff": `GENIE_AUTH_MODE=dev bun packages/genie-bff/src/cli.ts --manifest projects/${city}/city.manifest.json`,
    "start:frontend": `bun run --cwd projects/${city}/frontend dev`,
    "build:frontend": `bun run --cwd projects/${city}/frontend build`,
  },
};
writeFileSync(join(outDir, "package.json"), JSON.stringify(exportedPkg, null, 2) + "\n", "utf8");

// Generate single-city pyproject.toml with city-specific name & description.
const rootPy = readFileSync(join(ROOT, "pyproject.toml"), "utf8");
const exportedPy = rootPy
  .replace('name = "genai-for-good-cities"', `name = "genai-for-good-${city}"`)
  .replace(
    /^description = .*$/m,
    `description = "Apache-2.0 GENIE.AI + OPEA standalone submission for ${manifest.display_name} (+ Zindi Phase 1 Assessment)"`,
  );
writeFileSync(join(outDir, "pyproject.toml"), exportedPy, "utf8");

// Promote city README to standalone repo root.
const cityReadme = join(srcCityDir, "README.md");
if (existsSync(cityReadme)) {
  cpSync(cityReadme, join(outDir, "README.md"));
}

// Ensure projects/__init__.py exists for clean Python module resolution in standalone export.
writeFileSync(join(outDir, "projects", "__init__.py"), "# SPDX-License-Identifier: Apache-2.0\n", "utf8");

// Generate fresh lockfiles (uv.lock + bun.lock) so CI's `--frozen` / `--frozen-lockfile` commands pass out of the box.
const uvLock = Bun.spawnSync(["uv", "lock"], { cwd: outDir, stdout: "pipe", stderr: "pipe" });
if (uvLock.exitCode !== 0) {
  console.error("Failed to generate uv.lock in exported directory:", uvLock.stderr.toString());
  process.exit(1);
}
const bunLock = Bun.spawnSync(["bun", "install", "--lockfile-only"], { cwd: outDir, stdout: "pipe", stderr: "pipe" });
if (bunLock.exitCode !== 0) {
  console.error("Failed to generate bun.lock in exported directory:", bunLock.stderr.toString());
  process.exit(1);
}

console.log(`Exported standalone single-city submission repo for '${city}' (with uv.lock & bun.lock) -> ${outDir}`);
