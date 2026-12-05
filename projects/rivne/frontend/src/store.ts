// SPDX-License-Identifier: Apache-2.0
import { createToaster, describeError, errorText, GenieBffClient, HttpError } from "@genai-cities/genie-ui";
import { computed, reactive, watch } from "vue";
import { LOCALES, type RivneLocale } from "./locales.ts";
import type {
  AdvisorProfileSummary,
  AdvisorRole,
  BuildingProfile,
  CataloguePayload,
  PersonaId,
  ProfileForm,
  RangeTriple,
  ReportFormat,
  ScenarioItem,
  ScenarioRun,
  StaleConflict,
  ViewId,
} from "./types.ts";
import { fill, UI_COPY } from "./ui-copy.ts";

const API = "/api/domain/rivne";
export const DEFAULT_AS_OF = "2026-12-04";
export const GRANT_STEPS: Array<number | null> = [null, 0, 0.4, 0.5, 0.7];
export const PATCHABLE_FIELDS = [
  "annual_heating_gcal",
  "floor_area_m2",
  "heating_system",
  "legal_form",
  "has_building_itp",
  "critical_load_kw",
] as const;
const NUMERIC_PATCH_FIELDS = new Set(["annual_heating_gcal", "floor_area_m2", "critical_load_kw", "floors"]);

const ADVISOR_NAMES: Record<AdvisorRole, string> = {
  energy_advisor: "Olena (Energy Efficiency Office)",
  municipal_energy_manager: "Municipal Energy Manager",
};

export const DISTRICTS: Array<{ value: string; uk: string }> = [
  { value: "Tsentr", uk: "Центр" },
  { value: "Pivnichnyi", uk: "Північний" },
  { value: "Yuvileinyi", uk: "Ювілейний" },
  { value: "Basiv Kut", uk: "Басів Кут" },
  { value: "Boiarka", uk: "Боярка" },
  { value: "Hrabnyk", uk: "Грабник" },
  { value: "Novyi Dvir", uk: "Новий Двір" },
  { value: "Chaika", uk: "Чайка" },
  { value: "Other Rivne district", uk: "Інший район Рівного" },
];

const BLANK_RESILIENCE = {
  critical_load_kw: null,
  outage_hours_per_day: null,
  diesel_generator_litres_per_month: null,
} as const;

const EMPTY_FORM: ProfileForm = {
  track: "residential_hoa",
  legal_form: null,
  district: null,
  building_type: null,
  construction_year: null,
  floors: null,
  floor_area_m2: null,
  heating_system: null,
  has_building_itp: null,
  connected_to_municipal_ctp: null,
  annual_heating_gcal: null,
  annual_gas_m3: null,
  annual_electricity_kwh: null,
  heating_season_days_observed: null,
  ...BLANK_RESILIENCE,
  include_industrial_process_audit: false,
  comfort_concerns: [],
};

const PERSONA_FORMS: Record<Exclude<PersonaId, "olena">, ProfileForm> = {
  andriy: {
    track: "residential_hoa",
    legal_form: "OSBB",
    district: "Pivnichnyi",
    building_type: "panel_multi_apartment",
    construction_year: 1978,
    floors: 9,
    floor_area_m2: 4200,
    heating_system: "district_heating",
    has_building_itp: false,
    connected_to_municipal_ctp: true,
    annual_heating_gcal: 540,
    annual_gas_m3: null,
    annual_electricity_kwh: null,
    heating_season_days_observed: 180,
    ...BLANK_RESILIENCE,
    include_industrial_process_audit: false,
    comfort_concerns: ["low_indoor_temperature", "wall_dampness", "window_drafts"],
  },
  iryna: {
    track: "sme_premises",
    legal_form: "SME",
    district: "Yuvileinyi",
    building_type: "bakery_premises",
    construction_year: 1988,
    floors: 1,
    floor_area_m2: 180,
    heating_system: "electric",
    has_building_itp: false,
    connected_to_municipal_ctp: false,
    annual_heating_gcal: null,
    annual_gas_m3: null,
    annual_electricity_kwh: 38000,
    heating_season_days_observed: 180,
    critical_load_kw: 12,
    outage_hours_per_day: 6,
    diesel_generator_litres_per_month: 420,
    include_industrial_process_audit: false,
    comfort_concerns: ["power_outages", "window_drafts"],
  },
  kindergarten: {
    track: "municipal_building",
    legal_form: "municipal",
    district: "Basiv Kut",
    building_type: "kindergarten",
    construction_year: 1982,
    floors: 2,
    floor_area_m2: 1450,
    heating_system: "district_heating",
    has_building_itp: false,
    connected_to_municipal_ctp: true,
    annual_heating_gcal: 215,
    annual_gas_m3: null,
    annual_electricity_kwh: null,
    heating_season_days_observed: 180,
    ...BLANK_RESILIENCE,
    include_industrial_process_audit: false,
    comfort_concerns: ["low_indoor_temperature", "window_drafts"],
  },
};

function cloneForm(form: ProfileForm): ProfileForm {
  return { ...form, comfort_concerns: [...form.comfort_concerns] };
}

export const client = new GenieBffClient("");
export const toaster = createToaster();

export const state = reactive({
  locale: "en" as RivneLocale,
  view: "profile" as ViewId,
  form: cloneForm(EMPTY_FORM),
  intakeText: "",
  intakeBusy: false,
  intakeResult: null as { fields: string[]; rejected: Record<string, string> } | null,
  creating: false,
  persona: null as PersonaId | null,
  formError: null as { status: number | null; title: string; message: string; field: string | null } | null,
  profile: null as BuildingProfile | null,
  capTokens: {} as Record<string, string>,
  run: null as ScenarioRun | null,
  running: false,
  asOf: DEFAULT_AS_OF,
  grantOverride: null as number | null,
  staleConflict: null as StaleConflict | null,
  exporting: null as ReportFormat | null,
  catalogue: null as CataloguePayload | null,
  catalogueAsOf: DEFAULT_AS_OF,
  catalogueOpen: false,
  catalogueLoading: false,
  advisor: null as { name: string; roles: string[]; role: AdvisorRole | null } | null,
  authBusy: false,
  authError: "",
  queue: [] as AdvisorProfileSummary[],
  queueLoading: false,
  inspecting: false,
  advisorRuns: [] as ScenarioRun[],
  patch: {
    field: "annual_heating_gcal" as string,
    value: "560",
    note: "Verified from annual district heating utility bill",
    busy: false,
  },
});

export const t = computed(() => LOCALES[state.locale]);
export const ui = computed(() => UI_COPY[state.locale]);
export const numberLocale = computed(() => (state.locale === "uk" ? "uk-UA" : "en-US"));
export const isAdvisor = computed(() => state.advisor !== null);

export const isRunStale = computed(() => {
  const { profile, run } = state;
  if (!profile || !run || profile.profile_id !== run.profile_id) return false;
  return profile.version !== run.profile_version;
});

export const isHeatTariffRun = computed(() => {
  const run = state.run;
  if (!run || run.track === "sme_premises") return false;
  return run.scenarios.some((s) => s.municipal_fiscal_payback_years.basis.includes("Gcal"));
});

export const actualHeatTariff = computed(
  () => state.catalogue?.conversions_and_tariffs.tariffs_uah.district_heating_actual_municipal_cost_per_gcal ?? 3850,
);

export function fmt(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toLocaleString(numberLocale.value, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function fmtCompact(value: number): string {
  const uk = state.locale === "uk";
  if (Math.abs(value) >= 1e6) return `${fmt(value / 1e6, 2)}${uk ? " млн" : "M"}`;
  if (Math.abs(value) >= 1e4) return `${fmt(value / 1e3, 0)}${uk ? " тис." : "k"}`;
  return fmt(value, 0);
}

export function currency(): string {
  return state.locale === "uk" ? "грн" : "UAH";
}

export function scenarioTitle(s: ScenarioItem): string {
  return state.locale === "uk" ? s.title_uk : s.title_en;
}

export function measureName(id: string): string {
  const m = state.catalogue?.measures.find((x) => x.measure_id === id);
  if (!m) return id;
  return state.locale === "uk" ? m.name_uk : m.name_en;
}

export function programmeName(id: string): string {
  const p = state.catalogue?.financing_programmes.find((x) => x.programme_id === id);
  if (!p) return id;
  return state.locale === "uk" ? p.name_uk : p.name_en;
}

export function fieldLabel(key: string): string {
  const p = t.value.profile;
  const labels: Record<string, string> = {
    track: p.trackLabel,
    legal_form: p.legalFormLabel,
    district: p.districtLabel,
    building_type: p.buildingTypeLabel,
    construction_year: p.yearLabel,
    floors: p.floorsLabel,
    floor_area_m2: p.areaLabel,
    heating_system: p.heatingLabel,
    has_building_itp: p.hasItpLabel,
    connected_to_municipal_ctp: p.connectedCtpLabel,
    annual_heating_gcal: p.gcalLabel,
    annual_gas_m3: p.gasLabel,
    annual_electricity_kwh: p.elecLabel,
    heating_season_days_observed: p.seasonDaysLabel,
    critical_load_kw: p.criticalKwLabel,
    outage_hours_per_day: p.outageHoursLabel,
    diesel_generator_litres_per_month: p.dieselLitresLabel,
    include_industrial_process_audit: p.smeProcessGuardLabel,
  };
  return labels[key] ?? key;
}

export function localized(en: string, uk: string | null | undefined): string {
  return state.locale === "uk" && uk ? uk : en;
}

export function localizedList(en: string[] | undefined, uk: string[] | undefined): string[] {
  return state.locale === "uk" && uk?.length ? uk : (en ?? []);
}

export function districtName(value: string): string {
  if (state.locale !== "uk") return value;
  return DISTRICTS.find((d) => d.value === value)?.uk ?? value;
}

export function fieldValue(key: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? ui.value.yes : ui.value.no;
  if (typeof value === "number") {
    if (key === "construction_year") return String(value);
    return fmt(value, Number.isInteger(value) ? 0 : 1);
  }
  const text = String(value);
  const maps: Record<string, Record<string, string>> = {
    legal_form: ui.value.legalFormOptions,
    building_type: ui.value.buildingTypeOptions,
    heating_system: ui.value.heatingOptions,
  };
  if (key === "track") return ui.value.trackOptions[text]?.label ?? text;
  if (key === "district") return districtName(text);
  return maps[key]?.[text] ?? text;
}

export function bandMid(r: RangeTriple | null | undefined): number {
  return r?.mid ?? 0;
}

function capHeaders(profileId?: string): Record<string, string> {
  const id = profileId ?? state.profile?.profile_id;
  const token = id ? state.capTokens[id] : undefined;
  return token ? { "x-capability-token": token } : {};
}

export function chatHeaders(): Record<string, string> {
  return capHeaders();
}

export async function fetchCatalogue() {
  state.catalogueLoading = true;
  try {
    const q = state.catalogueAsOf ? `?as_of=${encodeURIComponent(state.catalogueAsOf)}` : "";
    state.catalogue = await client.getJson<CataloguePayload>(`${API}/catalogue${q}`);
  } catch (err) {
    toaster.push(errorText(err), "error");
  } finally {
    state.catalogueLoading = false;
  }
}

export async function applyIntake() {
  const text = state.intakeText.trim();
  if (!text) return;
  state.intakeBusy = true;
  try {
    const res = await client.postJson<{
      parsed_fields: Record<string, unknown>;
      field_count: number;
      rejected_fields?: Record<string, string>;
    }>(`${API}/profiles/parse-intake`, { text });
    const p = res.parsed_fields;
    const form = state.form as unknown as Record<string, unknown>;
    for (const [key, val] of Object.entries(p)) {
      if (key in form && val !== null && val !== undefined) form[key] = val;
    }
    state.intakeResult = { fields: Object.keys(p), rejected: res.rejected_fields ?? {} };
    toaster.push(`${t.value.profile.intakeParsedPrefix} ${res.field_count}`, "ok");
  } catch (err) {
    toaster.push(errorText(err), "error");
  } finally {
    state.intakeBusy = false;
  }
}

export function toggleComfort(key: string) {
  const list = state.form.comfort_concerns;
  const idx = list.indexOf(key);
  if (idx >= 0) list.splice(idx, 1);
  else list.push(key);
}

export async function submitProfile(andRun: boolean) {
  state.creating = true;
  state.formError = null;
  try {
    const entered = Object.entries(state.form).map(([key, value]) => [key, value === "" ? null : value]);
    const created = await client.postJson<{ profile: BuildingProfile; capability_token: string }>(`${API}/profiles`, {
      ...Object.fromEntries(entered),
      comfort_concerns: [...state.form.comfort_concerns],
    });
    state.profile = created.profile;
    state.capTokens[created.profile.profile_id] = created.capability_token;
    state.run = null;
    state.staleConflict = null;
    toaster.push(fill(ui.value.profileCreated, { id: created.profile.profile_id, version: created.profile.version }), "ok");
    if (andRun) {
      await runScenarios();
      if (state.run) state.view = "scenarios";
    }
  } catch (err) {
    const info = describeError(err);
    state.formError = formErrorCopy(info.status, info.message);
    if (info.status !== 422) toaster.push(errorText(err), "error");
  } finally {
    state.creating = false;
  }
}

function formErrorCopy(status: number | null, detail: string) {
  const copy = ui.value;
  if (detail.startsWith("STREET_PII_REJECTED")) {
    return { status, title: copy.privacyGuard, message: copy.streetPiiError, field: "district" };
  }
  if (detail.startsWith("OUT_OF_SCOPE_SME_INDUSTRIAL_AUDIT")) {
    return { status, title: copy.scopeGuard, message: copy.smeScopeError, field: "include_industrial_process_audit" };
  }
  return { status, title: status === 422 ? copy.validationTitle : copy.requestFailed, message: detail, field: null };
}

let runSeq = 0;

export async function runScenarios(announce = false) {
  const profile = state.profile;
  if (!profile) return;
  const seq = ++runSeq;
  state.running = true;
  try {
    const result = await client.postJson<ScenarioRun>(
      `${API}/profiles/${encodeURIComponent(profile.profile_id)}/scenarios`,
      {
        as_of: state.asOf || null,
        include_grant_cofinancing: state.grantOverride === null || state.grantOverride > 0,
        grant_share_override: state.grantOverride,
      },
      capHeaders(profile.profile_id),
    );
    if (seq !== runSeq) return;
    state.run = result;
    state.staleConflict = null;
    if (state.advisor) state.advisorRuns = [result, ...state.advisorRuns.filter((r) => r.run_id !== result.run_id)];
    if (announce) toaster.push(fill(ui.value.runDone, { run: result.run_id, catalogue: result.catalogue_version }), "ok");
  } catch (err) {
    if (seq !== runSeq) return;
    toaster.push(errorText(err), "error");
  } finally {
    if (seq === runSeq) state.running = false;
  }
}

export async function setGrant(override: number | null) {
  state.grantOverride = override;
  if (state.profile) await runScenarios();
}

export async function downloadReport(format: ReportFormat, allowStale = false) {
  const run = state.run;
  if (!run) return;
  state.exporting = format;
  try {
    const params = new URLSearchParams({ format, lang: state.locale });
    if (allowStale) params.set("allow_stale", "true");
    await client.download(
      `${API}/scenario-runs/${encodeURIComponent(run.run_id)}/report?${params.toString()}`,
      `rivne-energy-report-${run.run_id}-${state.locale}${allowStale ? "-STALE" : ""}.${format}`,
      capHeaders(run.profile_id),
    );
    if (allowStale) state.staleConflict = null;
    toaster.push(`${ui.value.downloadStarted} · ${format.toUpperCase()}`, "ok");
  } catch (err) {
    if (err instanceof HttpError && err.status === 409) {
      state.staleConflict = {
        runId: run.run_id,
        runVersion: run.profile_version,
        profileVersion: state.profile?.profile_id === run.profile_id ? state.profile.version : null,
        detail: err.detail,
        format,
      };
    } else {
      toaster.push(errorText(err), "error");
    }
  } finally {
    state.exporting = null;
  }
}

export async function loadPersona(id: PersonaId) {
  if (id === "olena") {
    await signInAdvisor("energy_advisor");
    return;
  }
  state.persona = id;
  state.form = cloneForm(PERSONA_FORMS[id]);
  state.intakeResult = null;
  try {
    await submitProfile(true);
  } finally {
    state.persona = null;
  }
}

export async function signInAdvisor(role: AdvisorRole) {
  state.authBusy = true;
  state.authError = "";
  try {
    const res = await client.mintDevToken(role, ADVISOR_NAMES[role]);
    state.advisor = { name: res.name, roles: res.roles, role };
    state.view = "advisor";
    toaster.push(fill(ui.value.signedInAs, { name: res.name }), "ok");
    await loadQueue();
  } catch (err) {
    state.authError = errorText(err);
  } finally {
    state.authBusy = false;
  }
}

export async function signInWithBearer(token: string): Promise<boolean> {
  state.authBusy = true;
  state.authError = "";
  try {
    const ctx = await client.authenticateWithBearer(token);
    state.advisor = { name: ctx.name || ctx.sub, roles: ctx.roles, role: null };
    toaster.push(fill(ui.value.signedInAs, { name: state.advisor.name }), "ok");
    await loadQueue();
    return true;
  } catch (err) {
    state.authError = errorText(err);
    return false;
  } finally {
    state.authBusy = false;
  }
}

export function signOutAdvisor() {
  client.setToken(null);
  state.advisor = null;
  state.queue = [];
  state.advisorRuns = [];
  toaster.push(ui.value.signedOut, "info");
}

export async function loadQueue() {
  if (!state.advisor) return;
  state.queueLoading = true;
  try {
    const data = await client.getJson<{ profiles: AdvisorProfileSummary[] }>(`${API}/advisor/profiles`);
    state.queue = data.profiles;
  } catch (err) {
    toaster.push(errorText(err), "error");
  } finally {
    state.queueLoading = false;
  }
}

export async function inspectProfile(profileId: string) {
  state.inspecting = true;
  try {
    const id = encodeURIComponent(profileId);
    const [profile, runs] = await Promise.all([
      client.getJson<BuildingProfile>(`${API}/profiles/${id}`),
      client.getJson<{ runs: ScenarioRun[] }>(`${API}/profiles/${id}/scenario-runs`),
    ]);
    state.profile = profile;
    state.advisorRuns = runs.runs;
    state.run = runs.runs[0] ?? null;
    state.staleConflict = null;
  } catch (err) {
    toaster.push(errorText(err), "error");
  } finally {
    state.inspecting = false;
  }
}

function parsePatchValue(field: string, raw: string): unknown {
  if (NUMERIC_PATCH_FIELDS.has(field)) {
    const n = Number(raw);
    return Number.isNaN(n) ? raw : n;
  }
  if (field === "has_building_itp") return raw.toLowerCase() === "true";
  return raw;
}

export async function submitPatch() {
  const profile = state.profile;
  if (!profile || !state.advisor) return;
  const { field, value, note } = state.patch;
  state.patch.busy = true;
  try {
    state.profile = await client.patchJson<BuildingProfile>(`${API}/profiles/${encodeURIComponent(profile.profile_id)}`, {
      updates: { [field]: parsePatchValue(field, value) },
      expected_version: profile.version,
      note,
    });
    toaster.push(fill(ui.value.verifyApplied, { field: fieldLabel(field), version: state.profile.version }), "ok");
    await loadQueue();
  } catch (err) {
    if (err instanceof HttpError && err.status === 409) {
      toaster.push(`${ui.value.versionConflict} (${err.detail})`, "error");
      await inspectProfile(profile.profile_id);
    } else {
      toaster.push(errorText(err), "error");
    }
  } finally {
    state.patch.busy = false;
  }
}

export function initStore() {
  watch(
    () => state.locale,
    (val) => {
      document.documentElement.lang = val;
    },
    { immediate: true },
  );
  void fetchCatalogue();
}

export const TIER_ORDER = ["verified_municipal_record", "advisor_verified", "user_reported", "dated_reference_assumption"] as const;

export function tierTone(tier: string): "ok" | "info" | "accent" | "warn" {
  if (tier === "verified_municipal_record") return "ok";
  if (tier === "advisor_verified") return "info";
  if (tier === "dated_reference_assumption") return "warn";
  return "accent";
}
