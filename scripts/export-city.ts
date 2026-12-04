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
    filter: (p) =>
      !p.includes("node_modules") &&
      !p.includes("__pycache__") &&
      !p.includes(".pytest_cache") &&
      !p.includes(".venv") &&
      !p.includes("/dist"),
  });
}

// Copy root legal, config, CI workflow, and lockfiles.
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
for (const scriptFile of ["start-city.ts", "audit-licenses.ts"]) {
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

// Generate single-city root package.json referencing ONLY this city.
const rootPkg = JSON.parse(readFileSync(join(ROOT, "package.json"), "utf8")) as Record<string, unknown>;
const exportedPkg = {
  ...rootPkg,
  name: `genai-for-good-${city}`,
  workspaces: ["packages/genie-bff", "packages/genie-ui", `projects/${city}/frontend`],
  scripts: {
    typecheck: "bun check",
    lint: "bunx oxlint .",
    "lint:py": `uv run ruff check packages projects/${city}`,
    test: "bun test packages",
    "test:py": `uv run pytest -q packages projects/${city}`,
    "start:opea": `uv run uvicorn projects.${city}.backend.app:app --host 127.0.0.1 --port ${manifest.ports.opea}`,
    "start:bff": `bun packages/genie-bff/src/cli.ts --manifest projects/${city}/city.manifest.json`,
    "start:frontend": `bun run --cwd projects/${city}/frontend dev`,
    "build:frontend": `bun run --cwd projects/${city}/frontend build`,
  },
};
writeFileSync(join(outDir, "package.json"), JSON.stringify(exportedPkg, null, 2) + "\n", "utf8");

// Generate single-city pyproject.toml.
const rootPy = readFileSync(join(ROOT, "pyproject.toml"), "utf8");
const exportedPy = rootPy.replace(
  'name = "genai-for-good-cities"',
  `name = "genai-for-good-${city}"`,
);
writeFileSync(join(outDir, "pyproject.toml"), exportedPy, "utf8");

// Promote city README to standalone repo root.
const cityReadme = join(srcCityDir, "README.md");
if (existsSync(cityReadme)) {
  cpSync(cityReadme, join(outDir, "README.md"));
}

// Ensure projects/__init__.py exists for clean Python module resolution in standalone export.
writeFileSync(join(outDir, "projects", "__init__.py"), "# SPDX-License-Identifier: Apache-2.0\n", "utf8");

console.log(`Exported standalone single-city submission repo for '${city}' -> ${outDir}`);
