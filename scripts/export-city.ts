// SPDX-License-Identifier: Apache-2.0
/**
 * Exports a single city use case + its exact shared dependency closure into a
 * standalone Apache-2.0 repository directory ready for submission (Official Rules §7 & §16).
 *
 * Usage: bun scripts/export-city.ts <pristina|rivne|skopje> [--out <dir>] [--force] [--include-zindi]
 */
import { cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const args = Bun.argv.slice(2);
const city = args[0];
const outIdx = args.indexOf("--out");
const forceOverwrite = args.includes("--force");
const includeZindi = args.includes("--include-zindi");

if (!city || !["pristina", "rivne", "skopje"].includes(city)) {
  console.error("Usage: bun scripts/export-city.ts <pristina|rivne|skopje> [--out <dir>] [--force] [--include-zindi]");
  process.exit(1);
}

const srcCityDir = join(ROOT, "projects", city);
if (!existsSync(srcCityDir)) {
  console.error(`City directory does not exist: ${srcCityDir}`);
  process.exit(1);
}

const manifest = loadCityManifest(join(srcCityDir, "city.manifest.json"));
const outDir = outIdx >= 0 && args[outIdx + 1] ? resolve(args[outIdx + 1]!) : join(ROOT, "exports", city);

if (existsSync(outDir)) {
  const existingEntries = readdirSync(outDir);
  if (existingEntries.length > 0 && !forceOverwrite) {
    console.error(
      `Refusing to overwrite non-empty output directory '${outDir}'. Pass --force to replace non-.git contents safely.`,
    );
    process.exit(1);
  }
}

// Stage the entire export in a fresh temp directory before promoting into outDir (preserving any .git directory).
const stageDir = mkdtempSync(join(tmpdir(), `export-stage-${city}-`));
try {
  exportInto(stageDir);
  mkdirSync(outDir, { recursive: true });
  for (const entry of readdirSync(outDir)) {
    if (entry === ".git") continue;
    rmSync(join(outDir, entry), { recursive: true, force: true });
  }
  for (const entry of readdirSync(stageDir)) {
    cpSync(join(stageDir, entry), join(outDir, entry), { recursive: true });
  }
} finally {
  rmSync(stageDir, { recursive: true, force: true });
}

console.log(
  `Exported standalone single-city submission repo for '${city}' (with uv.lock & bun.lock${includeZindi ? ", including zindi-assessment" : ", excluding zindi-assessment per Zindi sharing rules"}) -> ${outDir}`,
);

function exportInto(targetDir: string) {
const outDir = targetDir;

function copyFiltered(src: string, dst: string) {
  cpSync(src, dst, {
    recursive: true,
    filter: (p) => {
      const norm = p.replaceAll("\\", "/");
      const base = norm.split("/").pop() ?? "";
      const baseLower = base.toLowerCase();
      if (
        baseLower.endsWith(".sqlite") ||
        baseLower.endsWith(".sqlite-wal") ||
        baseLower.endsWith(".sqlite-shm") ||
        baseLower.endsWith(".sqlite3") ||
        baseLower.endsWith(".sqlite3-wal") ||
        baseLower.endsWith(".sqlite3-shm") ||
        baseLower.endsWith(".db") ||
        baseLower.endsWith(".db-wal") ||
        baseLower.endsWith(".db-shm") ||
        baseLower.endsWith(".pem") ||
        baseLower.endsWith(".key") ||
        baseLower.endsWith(".p12") ||
        baseLower === ".env" ||
        (baseLower.startsWith(".env.") && baseLower !== ".env.example") ||
        base === ".DS_Store"
      ) {
        return false;
      }
      return (
        !norm.includes("/node_modules") &&
        !norm.includes("/__pycache__") &&
        !norm.includes("/.pytest_cache") &&
        !norm.includes("/.venv") &&
        !norm.includes("/dist") &&
        !norm.includes("/.audit") &&
        !norm.includes("/exports") &&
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
for (const scriptFile of ["audit-licenses.ts"]) {
  const full = join(ROOT, "scripts", scriptFile);
  if (existsSync(full)) cpSync(full, join(outDir, "scripts", scriptFile));
}

// Emit single-city scripts/start-city.ts with auto-open + --no-open and zero sibling-city references.
const singleStartCity = `// SPDX-License-Identifier: Apache-2.0
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const city = "${city}";
const rawArgs = Bun.argv.slice(2).filter((arg) => arg !== "--");
const noOpen = rawArgs.includes("--no-open") || process.env.GENIE_NO_OPEN === "1" || process.env.CI === "true";
const manifestPath = join(ROOT, "projects", city, "city.manifest.json");
if (!existsSync(manifestPath)) {
  console.error(\`City manifest not found: \${manifestPath}\`);
  process.exit(1);
}
const manifest = loadCityManifest(manifestPath);
const { opea, bff, frontend } = manifest.ports;
const uiUrl = \`http://127.0.0.1:\${frontend}\`;
console.log(\`Starting \${manifest.display_name} — OPEA :\${opea} | BFF :\${bff} | UI \${uiUrl}\${noOpen ? " (--no-open)" : " (auto-opening when ready)"}\`);
const devEnv = {
  ...process.env,
  GENIE_AUTH_MODE: process.env.GENIE_AUTH_MODE ?? "dev",
  BFF_HOST: process.env.BFF_HOST ?? "127.0.0.1",
};
const procs = [
  Bun.spawn(["uv", "run", "uvicorn", \`projects.\${city}.backend.app:app\`, "--host", "127.0.0.1", "--port", String(opea)], {
    cwd: ROOT,
    env: devEnv,
    stdout: "inherit",
    stderr: "inherit",
  }),
  Bun.spawn(["bun", "packages/genie-bff/src/cli.ts", "--manifest", manifestPath], {
    cwd: ROOT,
    env: devEnv,
    stdout: "inherit",
    stderr: "inherit",
  }),
  Bun.spawn(["bun", "run", "--cwd", join(ROOT, "projects", city, "frontend"), "dev", "--", "--host", "127.0.0.1", "--port", String(frontend)], {
    cwd: ROOT,
    env: devEnv,
    stdout: "inherit",
    stderr: "inherit",
  }),
];
let stopping = false;
function openBrowserUrl(url: string) {
  const cmd = process.platform === "darwin" ? ["open", url] : process.platform === "win32" ? ["cmd", "/c", "start", "", url] : ["xdg-open", url];
  try {
    Bun.spawn(cmd, { stdout: "ignore", stderr: "ignore" });
  } catch {
    // headless
  }
}
async function waitForReadyAndOpen() {
  const deadline = Date.now() + 30_000;
  let uiReady = false, bffReady = false, opeaReady = false;
  while (!stopping && Date.now() < deadline) {
    if (!uiReady) { try { if ((await fetch(uiUrl, { signal: AbortSignal.timeout(1000) })).ok) uiReady = true; } catch {} }
    if (!bffReady) { try { if ((await fetch(\`http://127.0.0.1:\${bff}/api/manifest\`, { signal: AbortSignal.timeout(1000) })).ok) bffReady = true; } catch {} }
    if (!opeaReady) { try { if ((await fetch(\`http://127.0.0.1:\${opea}/health\`, { signal: AbortSignal.timeout(1000) })).ok) opeaReady = true; } catch {} }
    if (uiReady && bffReady && opeaReady) {
      console.log(\`\\nReady: \${uiUrl}\`);
      if (!noOpen) openBrowserUrl(uiUrl);
      return;
    }
    await Bun.sleep(200);
  }
}
function shutdown() {
  if (stopping) return;
  stopping = true;
  for (const p of procs) {
    try {
      p.kill();
    } catch {
      // ignore
    }
  }
  process.exit(0);
}
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
void waitForReadyAndOpen();
await Promise.race(procs.map((p) => p.exited));
shutdown();
`;
writeFileSync(join(outDir, "scripts", "start-city.ts"), singleStartCity, "utf8");

// Emit single-city scripts/audit-submissions.ts containing ONLY this city's compliance checks.
const cityGuardBlock =
  city === "pristina"
    ? `  if (!m.footnote || !m.footnote.includes("1244")) failures.push("${city}: manifest footnote must include UNSCR 1244 (1999)");`
    : city === "rivne"
      ? `  if (m.supported_languages.includes("ru")) failures.push("${city}: manifest must not enable 'ru' locale");`
      : `  if (m.access_mode !== "staff_only") failures.push("${city}: access_mode must be staff_only in v1");
  if (!m.okf.required_chat_labels?.includes("review_status_approved")) failures.push("${city}: okf.required_chat_labels must enforce review_status_approved");`;

const cityDocGuardBlock =
  city === "pristina"
    ? `  if (!text.includes("1244")) failures.push("${city}: " + item.label + " missing UNSCR 1244 (1999) footnote");
  if (/\\bKosovo\\s+is\\s+a\\s+country\\b/i.test(text) || /\\bcountry\\s+of\\s+Kosovo\\b/i.test(text)) failures.push("${city}: " + item.label + " calls Kosovo a country");`
    : "";

const cityFrontendGuardBlock =
  city === "pristina"
    ? `const feSrc = join(cityDir, "frontend", "src");
if (existsSync(feSrc)) {
  const walkFe = (dir: string): string[] => {
    const out: string[] = [];
    for (const ent of readdirSync(dir, { withFileTypes: true })) {
      const full = join(dir, ent.name);
      if (ent.isDirectory()) out.push(...walkFe(full));
      else if (ent.isFile()) out.push(full);
    }
    return out;
  };
  if (!walkFe(feSrc).some((f) => readFileSync(f, "utf8").includes("1244"))) {
    failures.push("pristina: frontend/src must render the UNSCR 1244 (1999) footnote");
  }
}`
    : "";

const fsImports = "existsSync, readdirSync, readFileSync";
const singleAuditScript = `// SPDX-License-Identifier: Apache-2.0
import { ${fsImports} } from "node:fs";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const CITY = "${city}";
const STRICT_FINAL = Bun.argv.includes("--strict-final");
const REQUIRED_DOSSIER_FILES = [
  "narrative-proposal.md",
  "responsible-ai-ethics.md",
  "genie-ai-integration.md",
  "pilot-and-budget-plan.md",
  "pitch-deck.md",
  "submission-checklist.md",
];
const FORBIDDEN_COMMERCIAL_VENDORS = [/\\bAWS\\b/, /\\bAmazon Web Services\\b/i, /\\bGoogle Cloud\\b/i, /\\bAzure\\b/, /\\bOpenAI API\\b/i, /\\bAnthropic\\b/i, /\\bmacOS\\b/];
const REAL_EMAIL_RE = /\\b[A-Za-z0-9._%+-]+@(?!example\\.(?:com|org|gov)|placeholder\\.invalid)[A-Za-z0-9.-]+\\.[A-Za-z]{2,}\\b/g;

const failures: string[] = [];
const cityDir = join(ROOT, "projects", CITY);
const m = loadCityManifest(join(cityDir, "city.manifest.json"));
if (m.city_id !== CITY) failures.push(\`city_id mismatch: \${m.city_id}\`);
${cityGuardBlock}

const subDir = join(cityDir, "submission");
const assetsDir = join(subDir, "assets");
const svgFiles = existsSync(assetsDir) ? readdirSync(assetsDir).filter((f) => f.endsWith(".svg")).sort() : [];
if (svgFiles.length < 5) failures.push(\`expected at least 5 SVG visuals in submission/assets/, found \${svgFiles.length}\`);
const pdfPath = join(subDir, "presentation.pdf");
if (!existsSync(pdfPath) || !readFileSync(pdfPath).subarray(0, 5).toString("utf8").startsWith("%PDF-")) {
  failures.push("missing or invalid submission/presentation.pdf");
}

const docsToAudit = [
  ...REQUIRED_DOSSIER_FILES.map((doc) => ({ label: \`submission/\${doc}\`, path: join(subDir, doc), isSubmissionDoc: true })),
  { label: "submission/presentation.html", path: join(subDir, "presentation.html"), isSubmissionDoc: true },
  ...svgFiles.map((f) => ({ label: \`submission/assets/\${f}\`, path: join(assetsDir, f), isSubmissionDoc: false })),
  { label: "README.md", path: join(ROOT, "README.md"), isSubmissionDoc: false },
];

for (const item of docsToAudit) {
  const p = item.path;
  if (!existsSync(p)) {
    failures.push(\`missing \${item.label}\`);
    continue;
  }
  const text = readFileSync(p, "utf8");
  if (item.isSubmissionDoc && text.trim().length < 400) failures.push(\`\${item.label} unexpectedly short\`);
  for (const pat of FORBIDDEN_COMMERCIAL_VENDORS) {
    if (pat.test(text)) failures.push(\`\${item.label} matches vendor denylist \${pat}\`);
  }
  const emails = text.match(REAL_EMAIL_RE);
  if (emails) failures.push(\`\${item.label} contains non-placeholder email(s): \${emails.join(", ")}\`);
  if (STRICT_FINAL) {
    const strippedInstructional = text.replace(/\`\\[FILL_IN(?::\\s*\\.\\.\\.)?\\]\`/g, "");
    if (strippedInstructional.includes("[FILL_IN")) failures.push(\`\${item.label} still has [FILL_IN placeholder\`);
  }
${cityDocGuardBlock}
}
${cityFrontendGuardBlock}

if (failures.length > 0) {
  console.error("SUBMISSION AUDIT FAILED:\\n" + failures.map((f) => "  - " + f).join("\\n"));
  process.exit(1);
}
console.log(\`SUBMISSION CHECKS PASSED (\${CITY}): verified manifest schema, 6-doc dossier completeness, vendor denylist, PII email scan, and city guardrails.\`);
`;
writeFileSync(join(outDir, "scripts", "audit-submissions.ts"), singleAuditScript, "utf8");

// Copy shared dependency closure (strictly single-city: excludes the other 2 cities, and excludes
// packages/zindi-assessment by default so publishing a city repo never violates Zindi code-sharing rules).
const sharedClosure = [
  "packages/genie-overlay",
  "packages/genie-bff",
  "packages/genie-ui",
  ...(includeZindi ? ["packages/zindi-assessment"] : []),
  "infra",
  `projects/${city}`,
];
for (const rel of sharedClosure) {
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
    [city]: "bun scripts/start-city.ts",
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

// Generate single-city pyproject.toml with city-specific name, description, and workspace members.
const rootPy = readFileSync(join(ROOT, "pyproject.toml"), "utf8");
let exportedPy = rootPy
  .replace('name = "genai-for-good-cities"', `name = "genai-for-good-${city}"`)
  .replace(
    /^description = .*$/m,
    `description = "Apache-2.0 GENIE.AI + OPEA standalone submission for ${manifest.display_name}"`,
  );
if (!includeZindi) {
  exportedPy = exportedPy
    .replace(/^\s*"zindi-assessment",\s*\n/m, "")
    .replace(/^\s*"packages\/zindi-assessment",\s*\n/m, "")
    .replace(/^zindi-assessment\s*=\s*\{\s*workspace\s*=\s*true\s*\}\s*\n/m, "");
}
writeFileSync(join(outDir, "pyproject.toml"), exportedPy, "utf8");

// Promote city README to standalone repo root, rewriting relative submission/ links and removing monorepo-only export blocks.
const cityReadme = join(srcCityDir, "README.md");
if (existsSync(cityReadme)) {
  let readmeTxt = readFileSync(cityReadme, "utf8");
  readmeTxt = readmeTxt.replace(/\(submission\//g, `(projects/${city}/submission/`);
  readmeTxt = readmeTxt.replace(
    /\n## (?:Standalone single-city export|Export standalone single-city repository)[\s\S]*?(?=\n## |\n*$)/g,
    "\n",
  );
  readmeTxt = readmeTxt.replace(
    /Before (?:publishing or )?linking a (?:public )?repository in the IEEE Funding Portal[\s\S]*?```bash\s*\nbun scripts\/export-city\.ts[^\n]*\n```\s*\n*/g,
    "",
  );
  readmeTxt = readmeTxt.replace(
    /Export this city alone with `bun scripts\/export-city\.ts [^`]+`[^\n]*/g,
    "This standalone repository contains ONLY this single city track. Keep this repository private until written organizer confirmation under Official Rules §16.",
  );
  writeFileSync(join(outDir, "README.md"), readmeTxt, "utf8");
}

// Scrub sibling-city & multi-city monorepo references inside the exported submission-checklist.md
// so the standalone repository is 100% single-city clean (Official Rules §7 & §16).
const exportedChecklist = join(outDir, "projects", city, "submission", "submission-checklist.md");
if (existsSync(exportedChecklist)) {
  const otherCities = ["pristina", "rivne", "skopje"].filter((c) => c !== city);
  let cl = readFileSync(exportedChecklist, "utf8");
  cl = cl
    .replaceAll("3-city development monorepo", "standalone single-city repository")
    .replaceAll("(Pristina, Rivne, OR Skopje)", `(${manifest.display_name})`)
    .replaceAll("with zero files from Pristina or Rivne:", "containing only this single city track:")
    .replaceAll("with zero files from Pristina or Skopje:", "containing only this single city track:")
    .replaceAll("with zero files from Rivne or Skopje:", "containing only this single city track:")
    .replace(
      /Export ONLY [^\n]+ using `bun scripts\/export-city\.ts [^`]+`[^\n]*/g,
      "This standalone single-city repository is already exported for this single city track. Keep it private until written organizer confirmation under Official Rules Section 16.",
    )
    .replace(
      /Export ONLY [^\n]+ with `bun scripts\/export-city\.ts [^`]+`[^\n]*/g,
      "This standalone single-city repository is already exported for this single city track. Keep it private until written organizer confirmation under Official Rules Section 16.",
    )
    .replace(
      /Always export the standalone single-city [^\n]+ using `bun scripts\/export-city\.ts [^`]+`[^\n]*/g,
      "This standalone single-city repository is already exported for this single city track. Keep it private until written organizer confirmation under Official Rules Section 16.",
    )
    .replace(
      /```bash\s*\nbun scripts\/export-city\.ts[^\n]*\n(?:bun scripts\/verify-export\.ts[^\n]*\n)?```\s*/g,
      "> Standalone single-city repository already exported (`projects/` contains only this city track; `packages/zindi-assessment` is omitted).\n",
    )
    .replace(
      /Run (?:the single-city exporter )?from the (?:workspace|monorepo) root[^\n]*:\s*\n/g,
      "Verify this exported single-city repository:\n",
    );
  for (const other of otherCities) {
    cl = cl.replace(new RegExp(`\\b${other}\\b`, "gi"), "other cities");
  }
  writeFileSync(exportedChecklist, cl, "utf8");
}

// Ensure projects/__init__.py exists for clean Python module resolution in standalone export.
writeFileSync(join(outDir, "projects", "__init__.py"), "# SPDX-License-Identifier: Apache-2.0\n", "utf8");

// Seed the monorepo lockfiles before re-locking so audited dependency pins stay deterministic while pruning sibling workspaces.
for (const lockFile of ["uv.lock", "bun.lock"]) {
  const srcLock = join(ROOT, lockFile);
  if (existsSync(srcLock)) cpSync(srcLock, join(outDir, lockFile));
}

// Refresh lockfiles (uv.lock + bun.lock) so CI's `--frozen` / `--frozen-lockfile` commands pass out of the box.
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
}
