// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

export type CityId = "pristina" | "rivne" | "skopje" | "reference";
export type AccessMode = "staff_only" | "public_with_staff_mode";
export type OkfMode = "legacy" | "hybrid" | "okf_only";

export interface RoleDefinition {
  id: string;
  label: string;
  description: string;
  can_write: boolean;
  can_approve?: boolean;
}

export interface CityManifest {
  city_id: CityId;
  display_name: string;
  subtitle: string;
  footnote?: string;
  access_mode: AccessMode;
  supported_languages: string[];
  default_language: string;
  ports: {
    opea: number;
    bff: number;
    frontend: number;
  };
  okf: {
    mode: OkfMode;
    default_graph: string;
    authorized_graphs: string[];
    required_chat_labels?: string[];
  };
  roles: RoleDefinition[];
  approver_roles?: string[];
  disclaimers: {
    banner: string;
    chat_footer?: string;
  };
  feature_flags: Record<string, boolean>;
}

const VALID_ACCESS_MODES = new Set<AccessMode>(["staff_only", "public_with_staff_mode"]);
const VALID_OKF_MODES = new Set<OkfMode>(["legacy", "hybrid", "okf_only"]);

export function validateCityManifest(raw: unknown): CityManifest {
  if (!raw || typeof raw !== "object") {
    throw new Error("City manifest must be a JSON object");
  }
  const m = raw as Record<string, unknown>;
  if (typeof m.city_id !== "string" || !m.city_id.trim()) {
    throw new Error("City manifest requires non-empty city_id");
  }
  if (typeof m.display_name !== "string" || !m.display_name.trim()) {
    throw new Error("City manifest requires display_name");
  }
  if (!VALID_ACCESS_MODES.has(m.access_mode as AccessMode)) {
    throw new Error(`Invalid access_mode: ${String(m.access_mode)}`);
  }
  if (!Array.isArray(m.supported_languages) || m.supported_languages.length === 0) {
    throw new Error("City manifest requires non-empty supported_languages");
  }
  if (typeof m.default_language !== "string" || !m.supported_languages.includes(m.default_language)) {
    throw new Error("default_language must be included in supported_languages");
  }
  const okf = m.okf as Record<string, unknown> | undefined;
  if (!okf || !VALID_OKF_MODES.has(okf.mode as OkfMode)) {
    throw new Error("City manifest requires valid okf.mode");
  }
  const ports = m.ports as Record<string, unknown> | undefined;
  if (!ports || typeof ports.opea !== "number" || typeof ports.bff !== "number" || typeof ports.frontend !== "number") {
    throw new Error("City manifest requires numeric ports { opea, bff, frontend }");
  }
  return m as unknown as CityManifest;
}

export function loadCityManifest(manifestPath: string): CityManifest {
  const abs = resolve(manifestPath);
  const parsed = JSON.parse(readFileSync(abs, "utf8")) as unknown;
  return validateCityManifest(parsed);
}
