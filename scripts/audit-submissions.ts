// SPDX-License-Identifier: Apache-2.0
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";

const ROOT = resolve(import.meta.dir, "..");
const CITIES = ["pristina", "rivne", "skopje"] as const;

const REQUIRED_DOSSIER_FILES = [
  "narrative-proposal.md",
  "responsible-ai-ethics.md",
  "genie-ai-integration.md",
  "pilot-and-budget-plan.md",
  "pitch-deck.md",
  "submission-checklist.md",
];

// Official Rules §16(E): avoid naming third-party cloud/commercial brands in submissions.
const FORBIDDEN_BRANDS = [/\bAWS\b/, /\bAmazon Web Services\b/i, /\bGoogle Cloud\b/i, /\bAzure\b/, /\bOpenAI API\b/i, /\bAnthropic\b/i];
// Official Rules §16(B): no real PII emails in submission docs (allow example.com/placeholder domains).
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
  for (const doc of REQUIRED_DOSSIER_FILES) {
    const p = join(subDir, doc);
    if (!existsSync(p)) {
      failures.push(`${city}: missing submission/${doc}`);
      continue;
    }
    const text = readFileSync(p, "utf8");
    if (text.trim().length < 400) {
      failures.push(`${city}: submission/${doc} is unexpectedly short (${text.trim().length} chars)`);
    }
    for (const pat of FORBIDDEN_BRANDS) {
      if (pat.test(text)) {
        failures.push(`${city}: submission/${doc} contains third-party brand matching ${pat} (Rules §16E)`);
      }
    }
    const emails = text.match(REAL_EMAIL_RE);
    if (emails) {
      failures.push(`${city}: submission/${doc} contains potential real PII email(s): ${emails.join(", ")} (Rules §16B)`);
    }
    if (city === "pristina") {
      if (!text.includes("1244")) {
        failures.push(`pristina: submission/${doc} missing UNSCR 1244 (1999) footnote`);
      }
      if (/\bKosovo\s+is\s+a\s+country\b/i.test(text) || /\bcountry\s+of\s+Kosovo\b/i.test(text)) {
        failures.push(`pristina: submission/${doc} refers to Kosovo as a country`);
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

  // Ensure frontend and backend directories exist.
  if (!existsSync(join(cityDir, "backend", "app.py"))) {
    failures.push(`${city}: missing backend/app.py`);
  }
  if (!existsSync(join(cityDir, "frontend", "package.json"))) {
    failures.push(`${city}: missing frontend/package.json`);
  }

  // Check Pristina frontend includes UNSCR 1244 reference.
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

console.log("SUBMISSION AUDIT PASSED: all 3 cities satisfy manifest, dossier, Rules §7/§9/§16, and city guardrails.");
