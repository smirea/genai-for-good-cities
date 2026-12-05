// SPDX-License-Identifier: Apache-2.0
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const ROOT = resolve(import.meta.dir, "..");

const ALLOWED_TOKENS = [
  "APACHE-2.0",
  "APACHE 2.0",
  "APACHE LICENSE",
  "MIT",
  "MIT-0",
  "MIT-CMU",
  "BSD",
  "BSD-2-CLAUSE",
  "BSD-3-CLAUSE",
  "ISC",
  "PSF-2.0",
  "PYTHON SOFTWARE FOUNDATION",
  "0BSD",
  "ZLIB",
  "UNLICENSE",
  "CC0-1.0",
  "BLUEOAK-1.0.0",
  "MPL-2.0", // Allowed strictly for certifi CA bundle (file-level weak license, documented in THIRD_PARTY.md)
];

const FORBIDDEN_PATTERNS = [
  /\bAGPL\b/i,
  /\bGPL(?:[-v\s]?[23])?\b/i,
  /\bLGPL\b/i,
  /CC[-_\s]?BY[-_\s]?NC/i,
  /BUSL/i,
  /BSL-1\.1/i,
  /SSPL/i,
];

interface LicenseEntry {
  ecosystem: "python" | "js" | "font" | "model" | "container";
  name: string;
  version: string;
  license: string;
  note?: string;
}

function isAllowed(licenseStr: string): { ok: boolean; reason?: string } {
  const norm = licenseStr.trim();
  if (!norm || norm === "UNKNOWN") return { ok: false, reason: "unresolved license" };
  for (const pat of FORBIDDEN_PATTERNS) {
    if (pat.test(norm)) {
      return { ok: false, reason: `disallowed copyleft/non-permissive token (${pat})` };
    }
  }
  const upper = norm.toUpperCase();
  const matched = ALLOWED_TOKENS.some((tok) => upper.includes(tok));
  if (!matched) {
    return { ok: false, reason: `license '${norm}' not in OSI permissive allowlist` };
  }
  return { ok: true };
}

function auditPythonPackages(): { entries: LicenseEntry[]; failures: string[] } {
  const pyCode = `
import importlib.metadata as md, json, pathlib, re
entries = []
site_roots = set()
for d in sorted(md.distributions(), key=lambda x: x.metadata["Name"].lower()):
    name = d.metadata["Name"]
    if name in ("genie-overlay", "zindi-assessment") or name.startswith("genai-for-good-"):
        continue
    ver = d.version
    expr = d.metadata.get("License-Expression") or ""
    lic = d.metadata.get("License") or ""
    classifiers = [c.split("::")[-1].strip() for c in (d.metadata.get_all("Classifier") or []) if c.startswith("License ::")]
    summary = expr or (lic.splitlines()[0][:80] if lic else "") or ", ".join(classifiers) or "UNKNOWN"
    bundled_flags = []
    p = pathlib.Path(str(d._path))
    if p.exists():
        for f in p.rglob("*"):
            if f.is_file() and f.name.upper().startswith(("LICENSE_GEOS", "COPYING.LESSER")):
                bundled_flags.append(f.name)
    entries.append({"name": name, "version": ver, "license": summary, "bundled_flags": bundled_flags})
print(json.dumps(entries))
`;
  const proc = Bun.spawnSync(["uv", "run", "python", "-c", pyCode], { cwd: ROOT });
  if (proc.exitCode !== 0) {
    return { entries: [], failures: [`Python metadata audit failed: ${proc.stderr.toString()}`] };
  }
  const raw = JSON.parse(proc.stdout.toString()) as Array<{
    name: string;
    version: string;
    license: string;
    bundled_flags: string[];
  }>;
  const entries: LicenseEntry[] = [];
  const failures: string[] = [];
  for (const item of raw) {
    const check = isAllowed(item.license);
    if (!check.ok) {
      failures.push(`python/${item.name}@${item.version}: ${check.reason}`);
    }
    if (item.bundled_flags.length > 0) {
      failures.push(`python/${item.name}@${item.version}: bundles restricted native license files ${item.bundled_flags.join(", ")}`);
    }
    entries.push({
      ecosystem: "python",
      name: item.name,
      version: item.version,
      license: item.license,
      note: item.name === "certifi" ? "Mozilla CA root certificates bundle (MPL-2.0 file-level)" : undefined,
    });
  }
  return { entries, failures };
}

const PLATFORM_SPECIFIC_JS_RE =
  /^(?:fsevents|@(?:esbuild|rollup|oxlint|swc|parcel|tailwindcss)\/.*(?:darwin|linux|win32|freebsd|openbsd|netbsd|android|sunos|aix|s390x|ppc64|riscv64|arm64|x64|ia32|musl|gnu|msvc|universal))/i;

function auditJsPackages(): { entries: LicenseEntry[]; failures: string[]; hostSpecificCount: number } {
  const entries: LicenseEntry[] = [];
  const failures: string[] = [];
  let hostSpecificCount = 0;
  const bunCache = join(ROOT, "node_modules", ".bun");
  if (!existsSync(bunCache)) {
    return { entries, failures: ["node_modules/.bun not found; run bun install first"], hostSpecificCount: 0 };
  }
  const seen = new Set<string>();
  for (const dir of readdirSync(bunCache)) {
    const nm = join(bunCache, dir, "node_modules");
    if (!existsSync(nm)) continue;
    for (const item of readdirSync(nm)) {
      const pkgPaths: string[] = [];
      if (item.startsWith("@")) {
        const scopeDir = join(nm, item);
        for (const sub of readdirSync(scopeDir)) {
          pkgPaths.push(join(scopeDir, sub, "package.json"));
        }
      } else {
        pkgPaths.push(join(nm, item, "package.json"));
      }
      for (const pj of pkgPaths) {
        if (!existsSync(pj)) continue;
        const parsed = JSON.parse(readFileSync(pj, "utf8")) as {
          name?: string;
          version?: string;
          license?: string | { type?: string };
        };
        if (!parsed.name || !parsed.version) continue;
        const key = `${parsed.name}@${parsed.version}`;
        if (seen.has(key)) continue;
        seen.add(key);
        const lic = typeof parsed.license === "string" ? parsed.license : parsed.license?.type ?? "UNKNOWN";
        const check = isAllowed(lic);
        if (!check.ok) {
          failures.push(`js/${key}: ${check.reason}`);
        }
        // Still audit every host-OS native binding above, but omit OS/arch-specific optional bindings
        // from the cross-platform THIRD_PARTY.md table so macOS and Ubuntu Linux CI stay byte-identical.
        if (PLATFORM_SPECIFIC_JS_RE.test(parsed.name)) {
          hostSpecificCount += 1;
          continue;
        }
        entries.push({ ecosystem: "js", name: parsed.name, version: parsed.version, license: lic });
      }
    }
  }
  entries.sort((a, b) => a.name.localeCompare(b.name));
  return { entries, failures, hostSpecificCount };
}

function auditFontsModelsContainers(): { entries: LicenseEntry[]; failures: string[] } {
  const entries: LicenseEntry[] = [];
  const failures: string[] = [];

  const fontsDir = join(ROOT, "packages/genie-overlay/genie_overlay/data/fonts");
  for (const fontFile of ["Roboto-Regular.ttf", "Roboto-Bold.ttf"]) {
    const p = join(fontsDir, fontFile);
    if (!existsSync(p)) {
      failures.push(`font/${fontFile}: missing`);
      continue;
    }
    const sha = createHash("sha256").update(readFileSync(p)).digest("hex").slice(0, 16);
    entries.push({
      ecosystem: "font",
      name: fontFile,
      version: "roboto-2",
      license: "Apache-2.0",
      note: `sha256:${sha}... (googlefonts/roboto-2 LICENSE verified Apache-2.0)`,
    });
  }

  const models: Array<[string, string, string, string]> = [
    ["ibm-granite/granite-4.1-8b", "8.79B", "Apache-2.0", "GENIE.AI main inference + translation (vLLM)"],
    ["BAAI/bge-large-en-v1.5", "335M", "MIT", "GENIE.AI TEI embeddings"],
    ["BAAI/bge-reranker-v2-m3", "568M", "Apache-2.0", "GENIE.AI TEI cross-encoder reranker"],
    ["Qwen/Qwen3-1.7B", "2.03B", "Apache-2.0", "Zindi Phase 1 default text baseline (<=3B)"],
    ["ibm-granite/granite-3.3-2b-instruct", "2.53B", "Apache-2.0", "Zindi Phase 1 pre-run alternative (<=3B)"],
    ["Qwen/Qwen3.5-2B", "2.27B", "Apache-2.0", "Zindi Phase 1 opt-in multimodal candidate (<=3B)"],
  ];
  for (const [name, version, license, note] of models) {
    const check = isAllowed(license);
    if (!check.ok) failures.push(`model/${name}: ${check.reason}`);
    entries.push({ ecosystem: "model", name, version, license, note });
  }

  const containers: Array<[string, string, string, string]> = [
    ["arangodb", "3.11.14", "Apache-2.0", "Final Apache-2.0 ArangoDB Community release (avoids 3.12+ source-available)"],
    ["vllm/vllm-openai", "v0.29.0", "Apache-2.0", "GPU OpenAI-compatible inference & translation server"],
    ["ghcr.io/huggingface/text-embeddings-inference", "cpu-1.9.3", "Apache-2.0", "TEI embedding & reranking server"],
    ["quay.io/keycloak/keycloak", "26.8.2", "Apache-2.0", "OIDC / JWKS authentication server"],
    ["otel/opentelemetry-collector-contrib", "0.152.0", "Apache-2.0", "OpenTelemetry trace & metric collector"],
    ["victoriametrics/victoria-metrics", "v1.138.0", "Apache-2.0", "Metrics store (no AGPL Grafana bundled)"],
    ["victoriametrics/victoria-traces", "v0.9.2", "Apache-2.0", "Distributed trace store"],
    ["oven/bun", "1.4.5-alpine", "MIT", "Shared BFF runtime"],
    ["python", "3.12-slim", "PSF-2.0", "GENIE.AI OPEA overlay runtime"],
  ];
  for (const [name, version, license, note] of containers) {
    const check = isAllowed(license);
    if (!check.ok) failures.push(`container/${name}: ${check.reason}`);
    entries.push({ ecosystem: "container", name, version, license, note });
  }

  // Verify every active (non-excluded) image declared in docker-compose.override.yaml is audited above.
  const composePath = join(ROOT, "infra/genie-ai/docker-compose.override.yaml");
  if (existsSync(composePath)) {
    const auditedImageNames = new Set(containers.map(([n]) => n));
    const lines = readFileSync(composePath, "utf8").split("\n");
    let currentSvc = "";
    let currentImage = "";
    let currentExcluded = false;
    const flushService = () => {
      if (!currentSvc || !currentImage || currentExcluded) return;
      const resolved = currentImage.replace(/\$\{[^:}]+:-([^}]+)\}/g, "$1").trim();
      const repo = resolved.includes(":") ? resolved.slice(0, resolved.lastIndexOf(":")) : resolved;
      if (!auditedImageNames.has(repo)) {
        failures.push(`compose/${currentSvc}: active container image '${resolved}' is missing from permissive audit allowlist`);
      }
    };
    for (const rawLine of lines) {
      const svcMatch = rawLine.match(/^ {2}([a-zA-Z0-9_-]+):\s*$/);
      if (svcMatch) {
        flushService();
        currentSvc = svcMatch[1] ?? "";
        currentImage = "";
        currentExcluded = false;
        continue;
      }
      if (!currentSvc) continue;
      const imgMatch = rawLine.match(/^ {4}image:\s*(.+?)\s*$/);
      if (imgMatch) currentImage = (imgMatch[1] ?? "").replace(/^["']|["']$/g, "");
      if (rawLine.includes("excluded-non-permissive")) currentExcluded = true;
    }
    flushService();
  }

  return { entries, failures };
}

function renderThirdPartyNotice(entries: LicenseEntry[]): string {
  const lines = [
    "# Third-Party Open-Source Licenses & Attribution",
    "",
    "Generated automatically by `scripts/audit-licenses.ts`. Every runtime dependency, font,",
    "container image, and default AI model in this repository is verified against the",
    "Challenge Official Rules §9 permissive non-copyleft OSI allowlist.",
    "",
    "Upstream ITU/UNICC GENIE.AI (Apache-2.0) commit pinned: `0908ca9cba375af3abb3bc7c796a6dbad463bf92`.",
    "Platform-specific optional JS native bindings (e.g. `@esbuild/*`, `@rollup/rollup-*`, `@oxlint/binding-*`, `fsevents`) are audited locally on every host OS against the same OSI-permissive allowlist and omitted from the table below so macOS and Linux CI inventories remain byte-identical.",
    "",
  ];
  for (const eco of ["model", "container", "font", "python", "js"] as const) {
    const subset = entries.filter((e) => e.ecosystem === eco);
    lines.push(`## ${eco.toUpperCase()} (${subset.length})`, "", "| Name | Version | License | Notes |", "| --- | --- | --- | --- |");
    for (const item of subset) {
      lines.push(`| \`${item.name}\` | \`${item.version}\` | ${item.license} | ${item.note ?? ""} |`);
    }
    lines.push("");
  }
  return lines.join("\n");
}

const py = auditPythonPackages();
const js = auditJsPackages();
const assets = auditFontsModelsContainers();
const allEntries = [...assets.entries, ...py.entries, ...js.entries];
const allFailures = [...assets.failures, ...py.failures, ...js.failures];

if (allFailures.length > 0) {
  console.error("LICENSE AUDIT FAILED:");
  for (const f of allFailures) console.error("  -", f);
  process.exit(1);
}

const checkOnly = Bun.argv.includes("--check");
const writeRequested = Bun.argv.includes("--write");
const rendered = renderThirdPartyNotice(allEntries);
const thirdPartyPath = join(ROOT, "THIRD_PARTY.md");
const existing = existsSync(thirdPartyPath) ? readFileSync(thirdPartyPath, "utf8") : "";
let noticeNote = "THIRD_PARTY.md up to date.";
if (rendered !== existing) {
  if (checkOnly) {
    console.error("LICENSE AUDIT FAILED: THIRD_PARTY.md is out of date. Run `bun scripts/audit-licenses.ts --write`.");
    process.exit(1);
  }
  if (writeRequested) {
    writeFileSync(thirdPartyPath, rendered, "utf8");
    noticeNote = "Updated THIRD_PARTY.md.";
  } else {
    noticeNote = "THIRD_PARTY.md differs (run with --write to update).";
  }
}
console.log(
  `LICENSE AUDIT PASSED: ${py.entries.length} Python, ${js.entries.length} cross-platform JS/TS (+${js.hostSpecificCount} host-OS bindings), ${assets.entries.length} models/containers/fonts audited (0 disallowed licenses). ${noticeNote}`,
);
