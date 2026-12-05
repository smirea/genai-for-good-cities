// SPDX-License-Identifier: Apache-2.0
import { resolve } from "node:path";

const ROOT = resolve(import.meta.dir, "..");

const steps: Array<[string, string[]]> = [
  ["oxlint", ["bunx", "oxlint", "."]],
  ["typecheck", ["bun", "run", "typecheck"]],
  ["bun test", ["bun", "test", "packages"]],
  ["ruff", ["uv", "run", "ruff", "check", "packages", "projects", "infra"]],
  ["pytest", ["uv", "run", "pytest", "-q"]],
  ["license audit", ["bun", "scripts/audit-licenses.ts", "--check"]],
  ["submission audit", ["bun", "scripts/audit-submissions.ts"]],
];

for (const [label, cmd] of steps) {
  console.log(`\n=== [${label}] ${cmd.join(" ")} ===`);
  const proc = Bun.spawnSync(cmd, { cwd: ROOT, stdout: "inherit", stderr: "inherit" });
  if (proc.exitCode !== 0) {
    console.error(`\nFAILED at step '${label}' (exit ${proc.exitCode})`);
    process.exit(proc.exitCode);
  }
}

console.log("\nALL VERIFICATION GATES PASSED.");
