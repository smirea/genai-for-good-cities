// SPDX-License-Identifier: Apache-2.0
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const STRICT_FINAL = Bun.argv.includes("--strict-final");

function detectCities(): string[] {
  const argIdx = Bun.argv.indexOf("--city");
  if (argIdx >= 0 && Bun.argv[argIdx + 1]) {
    const requested = Bun.argv[argIdx + 1]!;
    if (!existsSync(join(ROOT, "projects", requested))) {
      console.error(`Unknown city '${requested}': projects/${requested} does not exist.`);
      process.exit(1);
    }
    return [requested];
  }
  const projectsDir = join(ROOT, "projects");
  if (!existsSync(projectsDir)) return [];
  return readdirSync(projectsDir, { withFileTypes: true })
    .filter((e) => e.isDirectory() && !e.name.startsWith("__") && existsSync(join(projectsDir, e.name, "city.manifest.json")))
    .map((e) => e.name)
    .sort();
}

const CITIES = detectCities();

const REQUIRED_DOSSIER_FILES = [
  "narrative-proposal.md",
  "responsible-ai-ethics.md",
  "genie-ai-integration.md",
  "pilot-and-budget-plan.md",
  "pitch-deck.md",
  "submission-checklist.md",
];

// Automated denylist for major proprietary cloud/API/OS vendors (not an exhaustive trademark clearance).
const FORBIDDEN_COMMERCIAL_VENDORS = [
  /\bAWS\b/,
  /\bAmazon Web Services\b/i,
  /\bGoogle Cloud\b/i,
  /\bAzure\b/,
  /\bOpenAI API\b/i,
  /\bAnthropic\b/i,
  /\bmacOS\b/,
];
// Automated check for non-placeholder email addresses in submission docs (Rules §16B).
const REAL_EMAIL_RE = /\b[A-Za-z0-9._%+-]+@(?!example\.(?:com|org|gov)|placeholder\.invalid)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;

function walkFiles(dir: string): string[] {
  const out: string[] = [];
  if (!existsSync(dir)) return out;
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === "node_modules" || entry.name === "dist" || entry.name === "__pycache__") continue;
    const full = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walkFiles(full));
    else out.push(full);
  }
  return out;
}

const failures: string[] = [];
const warnings: string[] = [];

for (const city of CITIES) {
  const cityDir = join(ROOT, "projects", city);
  if (!existsSync(cityDir)) {
    failures.push(`${city}: project directory missing (${cityDir})`);
    continue;
  }

  const manifestPath = join(cityDir, "city.manifest.json");
  if (!existsSync(manifestPath)) {
    failures.push(`${city}: city.manifest.json missing`);
  } else {
    try {
      const m = loadCityManifest(manifestPath);
      if (m.city_id !== city) failures.push(`${city}: manifest city_id mismatch (${m.city_id})`);
      if (city === "rivne" && m.supported_languages.includes("ru")) {
        failures.push("rivne: manifest must not enable 'ru' locale");
      }
      if (city === "skopje") {
        if (m.access_mode !== "staff_only") failures.push("skopje: access_mode must be staff_only in v1");
        if (!m.okf.required_chat_labels?.includes("review_status_approved")) {
          failures.push("skopje: okf.required_chat_labels must enforce review_status_approved");
        }
      }
      if (city === "pristina" && (!m.footnote || !m.footnote.includes("1244"))) {
        failures.push("pristina: manifest footnote must include UN Security Council resolution 1244 (1999)");
      }
    } catch (err) {
      failures.push(`${city}: invalid city.manifest.json: ${String(err)}`);
    }
  }

  const subDir = join(cityDir, "submission");
  const assetsDir = join(subDir, "assets");
  const svgFiles = existsSync(assetsDir) ? readdirSync(assetsDir).filter((f) => f.endsWith(".svg")).sort() : [];
  if (svgFiles.length < 5) {
    failures.push(`${city}: expected at least 5 SVG visuals in submission/assets/, found ${svgFiles.length}`);
  }
  const pdfPath = join(subDir, "presentation.pdf");
  if (!existsSync(pdfPath) || !readFileSync(pdfPath).subarray(0, 5).toString("utf8").startsWith("%PDF-")) {
    failures.push(`${city}: missing or invalid submission/presentation.pdf`);
  }
  const docsToAudit: Array<{ label: string; path: string; isSubmissionDoc: boolean }> = [
    ...REQUIRED_DOSSIER_FILES.map((doc) => ({ label: `submission/${doc}`, path: join(subDir, doc), isSubmissionDoc: true })),
    { label: "submission/presentation.html", path: join(subDir, "presentation.html"), isSubmissionDoc: true },
    ...svgFiles.map((f) => ({ label: `submission/assets/${f}`, path: join(assetsDir, f), isSubmissionDoc: false })),
    { label: "README.md", path: join(cityDir, "README.md"), isSubmissionDoc: false },
  ];
  for (const item of docsToAudit) {
    const p = item.path;
    if (!existsSync(p)) {
      failures.push(`${city}: missing ${item.label}`);
      continue;
    }
    const text = readFileSync(p, "utf8");
    if (item.isSubmissionDoc && text.trim().length < 400) {
      failures.push(`${city}: ${item.label} is unexpectedly short (${text.trim().length} chars)`);
    }
    for (const pat of FORBIDDEN_COMMERCIAL_VENDORS) {
      if (pat.test(text)) {
        failures.push(`${city}: ${item.label} matches commercial cloud/API vendor denylist ${pat}`);
      }
    }
    const emails = text.match(REAL_EMAIL_RE);
    if (emails) {
      failures.push(`${city}: ${item.label} contains potential real PII email(s): ${emails.join(", ")} (Rules §16B)`);
    }
    if (STRICT_FINAL) {
      // Exempt ONLY exact instructional literals (`[FILL_IN]` or `[FILL_IN: ...]`), NOT real unfilled slots like `[FILL_IN: role summary...]`.
      const strippedInstructional = text.replace(/`\[FILL_IN(?::\s*\.\.\.)?\]`/g, "");
      if (strippedInstructional.includes("[FILL_IN")) {
        failures.push(`${city}: ${item.label} still contains [FILL_IN placeholder (--strict-final enabled)`);
      }
    }
    if (city === "pristina") {
      if (!text.includes("1244")) {
        failures.push(`pristina: ${item.label} missing UNSCR 1244 (1999) footnote`);
      }
      if (/\bKosovo\s+is\s+a\s+country\b/i.test(text) || /\bcountry\s+of\s+Kosovo\b/i.test(text)) {
        failures.push(`pristina: ${item.label} refers to Kosovo as a country`);
      }
    }
  }

  const checklistPath = join(subDir, "submission-checklist.md");
  if (existsSync(checklistPath)) {
    const cl = readFileSync(checklistPath, "utf8");
    if (!/ONLY ONE/i.test(cl) && !/one use case/i.test(cl)) {
      warnings.push(`${city}: submission-checklist.md should explicitly emphasize Official Rules §7 (submit ONE use case only)`);
    }
    if (!/export-city/i.test(cl)) {
      failures.push(`${city}: submission-checklist.md must instruct exporting standalone single-city repo via export-city.ts`);
    }
  }

  if (!existsSync(join(cityDir, "backend", "app.py"))) {
    failures.push(`${city}: missing backend/app.py`);
  }
  if (!existsSync(join(cityDir, "frontend", "package.json"))) {
    failures.push(`${city}: missing frontend/package.json`);
  }

  if (city === "pristina") {
    const feFiles = walkFiles(join(cityDir, "frontend", "src"));
    const has1244 = feFiles.some((f) => readFileSync(f, "utf8").includes("1244"));
    if (!has1244) {
      failures.push("pristina: frontend/src must render the UNSCR 1244 (1999) footnote");
    }
  }
}

if (warnings.length > 0) {
  console.warn("SUBMISSION AUDIT WARNINGS:");
  for (const w of warnings) console.warn("  -", w);
}

if (failures.length > 0) {
  console.error("SUBMISSION AUDIT FAILED:");
  for (const f of failures) console.error("  -", f);
  process.exit(1);
}

console.log(
  `SUBMISSION CHECKS PASSED (${CITIES.join(", ")}): verified manifest schema, 6-doc dossier completeness, ` +
    `commercial-vendor denylist (${FORBIDDEN_COMMERCIAL_VENDORS.length} patterns), non-placeholder email PII scan, and city guardrails ` +
    "(manual check still required for [FILL_IN] placeholders and §16E open-source trademark guidance).",
);
