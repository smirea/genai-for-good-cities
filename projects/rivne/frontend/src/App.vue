<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GenieBffClient, GenieChatPanel } from "@genai-cities/genie-ui";
import { computed, onMounted, reactive, ref, watch } from "vue";
import { LOCALES, type RivneLocale } from "./locales.ts";

interface FieldRecord {
  value: unknown;
  provenance: string;
  user_reported_value: unknown;
  advisor_verified_value: unknown;
  advisor_note: string | null;
  verified_by: string | null;
  verified_at: string | null;
}

interface AdvisorNote {
  actor_sub: string;
  actor_name: string;
  fields_updated: string[];
  note: string;
  timestamp: string;
  resulting_version: number;
}

interface BuildingProfile {
  profile_id: string;
  version: number;
  track: "residential_hoa" | "sme_premises" | "municipal_building";
  label?: string | null;
  completeness_score: number;
  missing_fields: string[];
  comfort_concerns: string[];
  fields: Record<string, FieldRecord>;
  provenance_summary: Record<string, string[]>;
  advisor_notes: AdvisorNote[];
  scope_notices: string[];
  privacy_notice: string;
}

interface RangeTriple {
  low: number;
  mid: number;
  high: number;
}

interface PaybackRange {
  low_years: number | null;
  mid_years: number | null;
  high_years: number | null;
  display_low: string;
  display_mid: string;
  display_high: string;
  exceeds_lifetime: boolean;
  basis: string;
}

interface ScenarioItem {
  scenario_id: string;
  title_en: string;
  title_uk: string;
  measures: string[];
  source_refs?: string[];
  measure_lifetime_years: number;
  capex_uah: RangeTriple;
  net_capex_after_grant_uah: RangeTriple;
  indicative_grant_share: number;
  eligible_financing: string[];
  legal_form_eligibility_note: string;
  legal_form_eligibility_note_uk?: string;
  heat_balance_breakdown?: {
    method: string;
    hdd_k_days?: number;
    r_before?: Record<string, number>;
    r_target?: Record<string, number>;
    specific_heat_before_kwh_m2: number;
    specific_heat_after_kwh_m2: number;
    wall_delta_kwh?: number;
    roof_delta_kwh?: number;
    windows_delta_kwh?: number;
    itp_delta_kwh?: number;
    capped_savings_kwh?: number;
    geometry_basis?: string;
  };
  annual_energy_savings_kwh: RangeTriple;
  annual_heating_savings_gcal: RangeTriple;
  annual_co2_reduction_tonnes: RangeTriple;
  outage_autonomy_hours: RangeTriple | null;
  owner_payback_years: PaybackRange;
  owner_payback_after_grant_years: PaybackRange;
  municipal_fiscal_payback_years: PaybackRange;
}

interface ScenarioRun {
  run_id: string;
  profile_id: string;
  profile_version: number;
  track?: string;
  inputs_hash: string;
  catalogue_version: string;
  catalogue_effective_date: string;
  as_of_date: string;
  catalogue_stale_warning: boolean;
  catalogue_staleness_notice: string | null;
  preliminary_not_an_energy_audit: boolean;
  disclaimer_en: string;
  disclaimer_uk: string;
  scope_notices: string[];
  data_quality_warnings?: string[];
  baseline_summary: {
    floor_area_m2: number;
    annual_heating_kwh: number;
    annual_heating_gcal: number;
    annual_heating_mwh: number;
    heating_season_normalization_factor: number;
    baseline_basis: string;
    diesel_generator_litres_per_year: number;
    diesel_generator_kwh_per_year: number;
  };
  scenarios: ScenarioItem[];
}

interface CatalogueMeasure {
  measure_id: string;
  name_en: string;
  name_uk: string;
  standard_ref: string;
  effective_date: string;
  validation_status: string;
  units: string;
  unit_cost_uah: RangeTriple;
  lifetime_years: number;
  limitations: string;
}

interface CatalogueFinancing {
  programme_id: string;
  name_en: string;
  name_uk: string;
  administrator: string;
  eligible_legal_forms: string[];
  indicative_grant_share: number;
  effective_date: string;
  validation_status: string;
  limitations: string;
}

interface CataloguePayload {
  catalogue_version: string;
  effective_date: string;
  as_of: string;
  age_days: number;
  stale_warning: boolean;
  staleness_notice: string | null;
  validation_status: string;
  conversions_and_tariffs: {
    gcal_to_mwh: number;
    natural_gas_kwh_per_m3: number;
    diesel_generator_kwh_per_litre: number;
    heating_season_standard_days: number;
    tariffs_uah: {
      district_heating_regulated_per_gcal: number;
      district_heating_actual_municipal_cost_per_gcal: number;
      electricity_residential_per_kwh: number;
      electricity_sme_per_kwh: number;
      diesel_per_litre: RangeTriple;
    };
  };
  measures: CatalogueMeasure[];
  financing_programmes: CatalogueFinancing[];
}

interface AdvisorProfileSummary {
  profile_id: string;
  label: string | null;
  track: string;
  version: number;
  completeness_score: number;
  legal_form: string | null;
  building_type: string | null;
  district: string | null;
}

const client = new GenieBffClient("");
const locale = ref<RivneLocale>("en");
const activeTab = ref<"profile" | "scenarios" | "chat" | "advisor">("profile");
const t = computed(() => LOCALES[locale.value]);

const busy = ref(false);
const statusBanner = ref("");
const errorBanner = ref("");

const currentProfile = ref<BuildingProfile | null>(null);
const capabilityToken = ref<string | null>(null);
const currentRun = ref<ScenarioRun | null>(null);
const catalogue = ref<CataloguePayload | null>(null);

const advisorSession = ref<{ name: string; roles: string[] } | null>(null);
const advisorProfiles = ref<AdvisorProfileSummary[]>([]);
const advisorBearerInput = ref("");

const form = reactive({
  track: "residential_hoa" as "residential_hoa" | "sme_premises" | "municipal_building",
  legal_form: "OSBB" as "OSBB" | "ZhBK" | "SME" | "municipal" | "unregistered_hoa",
  district: "Pivnichnyi",
  building_type: "panel_multi_apartment",
  construction_year: 1978 as number | null,
  floors: 9 as number | null,
  floor_area_m2: 4200 as number | null,
  heating_system: "district_heating" as "district_heating" | "individual_gas" | "electric" | "solid_fuel" | "heat_pump",
  has_building_itp: false,
  connected_to_municipal_ctp: true,
  annual_heating_gcal: 540 as number | null,
  annual_gas_m3: null as number | null,
  annual_electricity_kwh: null as number | null,
  heating_season_days_observed: 180 as number | null,
  critical_load_kw: null as number | null,
  outage_hours_per_day: null as number | null,
  diesel_generator_litres_per_month: null as number | null,
  include_industrial_process_audit: false,
  comfort_concerns: ["low_indoor_temperature", "wall_dampness", "window_drafts"] as string[],
});

const scenarioAsOf = ref("2026-12-04");
const includeGrants = ref(true);
const grantShareOverride = ref<number | null>(null);
const catalogueAsOf = ref("2026-12-04");
const freeTextIntake = ref("");

const advisorPatchField = ref("annual_heating_gcal");
const advisorPatchValue = ref("560");
const advisorPatchNote = ref("Verified from annual district heating utility bill");

function paybackBarWidth(years: number | null, maxYears = 30): number {
  if (years === null) return 320;
  return Math.max(12, Math.min(320, Math.round((years / maxYears) * 320)));
}

const runKpis = computed(() => {
  const run = currentRun.value;
  if (!run || !run.scenarios.length) return null;
  const area = Math.max(1, run.baseline_summary.floor_area_m2 || 1);
  const intensity = run.baseline_summary.annual_heating_kwh > 0
    ? `${(run.baseline_summary.annual_heating_kwh / area).toFixed(1)} kWh/m²·yr`
    : `${Math.round(run.baseline_summary.diesel_generator_litres_per_year).toLocaleString()} L/yr diesel`;
  const bestOwner = run.scenarios
    .map((s) => s.owner_payback_after_grant_years.mid_years)
    .filter((v): v is number => v !== null);
  const bestMuni = run.scenarios
    .map((s) => s.municipal_fiscal_payback_years.mid_years)
    .filter((v): v is number => v !== null);
  const maxCo2 = Math.max(...run.scenarios.map((s) => s.annual_co2_reduction_tonnes.mid));
  return {
    intensity,
    bestOwner: bestOwner.length ? `${Math.min(...bestOwner).toFixed(1)} yr` : "Resilience",
    bestMuni: bestMuni.length ? `${Math.min(...bestMuni).toFixed(1)} yr` : "N/A",
    maxCo2: `${maxCo2.toFixed(1)} t/yr`,
  };
});

async function applyFreeTextIntake() {
  if (!freeTextIntake.value.trim()) return;
  busy.value = true;
  errorBanner.value = "";
  try {
    const res = await client.postJson<{
      parsed_fields: Record<string, unknown>;
      field_count: number;
      rejected_fields?: Record<string, string>;
    }>("/api/domain/rivne/profiles/parse-intake", { text: freeTextIntake.value.trim() });
    const p = res.parsed_fields;
    if (p.track) form.track = p.track as typeof form.track;
    if (p.legal_form) form.legal_form = p.legal_form as typeof form.legal_form;
    if (p.building_type) form.building_type = String(p.building_type);
    if (typeof p.construction_year === "number") form.construction_year = p.construction_year;
    if (typeof p.floors === "number") form.floors = p.floors;
    if (typeof p.floor_area_m2 === "number") form.floor_area_m2 = p.floor_area_m2;
    if (p.heating_system) form.heating_system = p.heating_system as typeof form.heating_system;
    if (typeof p.has_building_itp === "boolean") form.has_building_itp = p.has_building_itp;
    if (typeof p.connected_to_municipal_ctp === "boolean") form.connected_to_municipal_ctp = p.connected_to_municipal_ctp;
    if (typeof p.annual_heating_gcal === "number") form.annual_heating_gcal = p.annual_heating_gcal;
    if (typeof p.annual_gas_m3 === "number") form.annual_gas_m3 = p.annual_gas_m3;
    if (typeof p.critical_load_kw === "number") form.critical_load_kw = p.critical_load_kw;
    if (typeof p.outage_hours_per_day === "number") form.outage_hours_per_day = p.outage_hours_per_day;
    if (typeof p.diesel_generator_litres_per_month === "number") {
      form.diesel_generator_litres_per_month = p.diesel_generator_litres_per_month;
    }
    const rejectedKeys = Object.keys(res.rejected_fields ?? {});
    const rejText = rejectedKeys.length ? ` ${t.value.profile.intakeRejectedPrefix} ${rejectedKeys.join(", ")}.` : "";
    statusBanner.value = `${t.value.profile.intakeParsedPrefix} ${res.field_count} ${t.value.profile.intakeParsedSuffix}${rejText}`;
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  } finally {
    busy.value = false;
  }
}

function onIncludeGrantsToggle() {
  if (!includeGrants.value) {
    grantShareOverride.value = 0;
  } else if (grantShareOverride.value === 0) {
    grantShareOverride.value = null;
  }
  if (currentProfile.value) {
    void runScenarios();
  }
}

async function setGrantSensitivity(override: number | null) {
  grantShareOverride.value = override;
  includeGrants.value = override === null ? true : override > 0;
  if (currentProfile.value) {
    await runScenarios();
  }
}

const isHeatTariffRun = computed(() => {
  if (!currentRun.value) return true;
  if (currentRun.value.track === "sme_premises") return false;
  return currentRun.value.scenarios.some((s) => s.municipal_fiscal_payback_years.basis.includes("Gcal"));
});

const actualMunicipalHeatTariff = computed(
  () => catalogue.value?.conversions_and_tariffs.tariffs_uah.district_heating_actual_municipal_cost_per_gcal ?? 3850,
);

const isRunStale = computed(() => {
  if (!currentProfile.value || !currentRun.value) return false;
  if (currentProfile.value.profile_id !== currentRun.value.profile_id) return false;
  return currentProfile.value.version !== currentRun.value.profile_version;
});

function authOrCapHeaders(): Record<string, string> {
  const extra: Record<string, string> = {};
  if (capabilityToken.value) {
    extra["x-capability-token"] = capabilityToken.value;
  }
  return extra;
}

function fmtNum(val: number): string {
  return Math.round(val).toLocaleString(locale.value === "uk" ? "uk-UA" : "en-US");
}

function fmtRange(r: RangeTriple): string {
  return `${fmtNum(r.low)} / ${fmtNum(r.mid)} / ${fmtNum(r.high)}`;
}

function fmtPayback(pb: PaybackRange): string {
  return `${pb.display_low} | ${pb.display_mid} | ${pb.display_high}`;
}

function toggleComfort(key: string) {
  const idx = form.comfort_concerns.indexOf(key);
  if (idx >= 0) form.comfort_concerns.splice(idx, 1);
  else form.comfort_concerns.push(key);
}

async function fetchCatalogue() {
  errorBanner.value = "";
  try {
    const q = catalogueAsOf.value ? `?as_of=${encodeURIComponent(catalogueAsOf.value)}` : "";
    catalogue.value = await client.getJson<CataloguePayload>(`/api/domain/rivne/catalogue${q}`);
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  }
}

async function submitProfile(andRunScenarios: boolean) {
  busy.value = true;
  errorBanner.value = "";
  statusBanner.value = "";
  try {
    const payload: Record<string, unknown> = {
      track: form.track,
      legal_form: form.legal_form,
      district: form.district || null,
      building_type: form.building_type || null,
      construction_year: form.construction_year || null,
      floors: form.floors || null,
      floor_area_m2: form.floor_area_m2 || null,
      heating_system: form.heating_system,
      has_building_itp: form.has_building_itp,
      connected_to_municipal_ctp: form.connected_to_municipal_ctp,
      annual_heating_gcal: form.annual_heating_gcal,
      annual_gas_m3: form.annual_gas_m3,
      annual_electricity_kwh: form.annual_electricity_kwh,
      heating_season_days_observed: form.heating_season_days_observed,
      critical_load_kw: form.critical_load_kw,
      outage_hours_per_day: form.outage_hours_per_day,
      diesel_generator_litres_per_month: form.diesel_generator_litres_per_month,
      include_industrial_process_audit: form.include_industrial_process_audit,
      comfort_concerns: [...form.comfort_concerns],
    };
    const created = await client.postJson<{ profile: BuildingProfile; capability_token: string }>(
      "/api/domain/rivne/profiles",
      payload,
    );
    currentProfile.value = created.profile;
    capabilityToken.value = created.capability_token;
    currentRun.value = null;
    statusBanner.value = `${t.value.profile.capabilityIssued} (${created.profile.profile_id}, v${created.profile.version}).`;
    if (andRunScenarios) {
      await runScenarios();
      activeTab.value = "scenarios";
    }
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  } finally {
    busy.value = false;
  }
}

let scenarioRequestSeq = 0;

async function runScenarios() {
  if (!currentProfile.value) return;
  const seq = ++scenarioRequestSeq;
  busy.value = true;
  errorBanner.value = "";
  try {
    const result = await client.postJson<ScenarioRun>(
      `/api/domain/rivne/profiles/${encodeURIComponent(currentProfile.value.profile_id)}/scenarios`,
      {
        as_of: scenarioAsOf.value || null,
        include_grant_cofinancing: includeGrants.value,
        grant_share_override: grantShareOverride.value,
      },
      authOrCapHeaders(),
    );
    if (seq !== scenarioRequestSeq) return;
    currentRun.value = result;
    statusBanner.value = `Scenario run ${result.run_id} (profile v${result.profile_version}, catalogue ${result.catalogue_version}).`;
  } catch (err) {
    if (seq !== scenarioRequestSeq) return;
    errorBanner.value = err instanceof Error ? err.message : String(err);
  } finally {
    if (seq === scenarioRequestSeq) {
      busy.value = false;
    }
  }
}

async function downloadReport(format: "pdf" | "md" | "json", allowStale = false) {
  if (!currentRun.value) return;
  errorBanner.value = "";
  try {
    const params = new URLSearchParams({
      format,
      lang: locale.value,
    });
    if (allowStale) params.set("allow_stale", "true");
    const resp = await fetch(
      `/api/domain/rivne/scenario-runs/${encodeURIComponent(currentRun.value.run_id)}/report?${params.toString()}`,
      { headers: client.headers(authOrCapHeaders()) },
    );
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}: ${await resp.text()}`);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `rivne-report-${currentRun.value.run_id}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  }
}

async function loadPersonaAndriy() {
  form.track = "residential_hoa";
  form.legal_form = "OSBB";
  form.district = "Pivnichnyi (synthetic fixture)";
  form.building_type = "panel_multi_apartment";
  form.construction_year = 1978;
  form.floors = 9;
  form.floor_area_m2 = 4200;
  form.heating_system = "district_heating";
  form.has_building_itp = false;
  form.connected_to_municipal_ctp = true;
  form.annual_heating_gcal = 540;
  form.annual_gas_m3 = null;
  form.annual_electricity_kwh = null;
  form.heating_season_days_observed = 180;
  form.critical_load_kw = null;
  form.outage_hours_per_day = null;
  form.diesel_generator_litres_per_month = null;
  form.include_industrial_process_audit = false;
  form.comfort_concerns = ["low_indoor_temperature", "wall_dampness", "window_drafts"];
  await submitProfile(true);
}

async function loadPersonaIryna() {
  form.track = "sme_premises";
  form.legal_form = "SME";
  form.district = "Yuvileinyi (synthetic fixture)";
  form.building_type = "bakery_premises";
  form.construction_year = 1988;
  form.floors = 1;
  form.floor_area_m2 = 180;
  form.heating_system = "electric";
  form.has_building_itp = false;
  form.connected_to_municipal_ctp = false;
  form.annual_heating_gcal = null;
  form.annual_gas_m3 = null;
  form.annual_electricity_kwh = 38000;
  form.heating_season_days_observed = 180;
  form.critical_load_kw = 12;
  form.outage_hours_per_day = 6;
  form.diesel_generator_litres_per_month = 420;
  form.include_industrial_process_audit = false;
  form.comfort_concerns = ["power_outages", "window_drafts"];
  await submitProfile(true);
}

async function loadPersonaKindergarten() {
  form.track = "municipal_building";
  form.legal_form = "municipal";
  form.district = "Basiv Kut (synthetic fixture)";
  form.building_type = "kindergarten";
  form.construction_year = 1982;
  form.floors = 2;
  form.floor_area_m2 = 1450;
  form.heating_system = "district_heating";
  form.has_building_itp = false;
  form.connected_to_municipal_ctp = true;
  form.annual_heating_gcal = 215;
  form.annual_gas_m3 = null;
  form.annual_electricity_kwh = null;
  form.heating_season_days_observed = 180;
  form.critical_load_kw = null;
  form.outage_hours_per_day = null;
  form.diesel_generator_litres_per_month = null;
  form.include_industrial_process_audit = false;
  form.comfort_concerns = ["low_indoor_temperature", "window_drafts"];
  await submitProfile(true);
}

async function signInAdvisor(role: "energy_advisor" | "municipal_energy_manager", name: string) {
  busy.value = true;
  errorBanner.value = "";
  try {
    const res = await client.mintDevToken(role, name);
    advisorSession.value = { name: res.name, roles: res.roles };
    await loadAdvisorProfiles();
    activeTab.value = "advisor";
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  } finally {
    busy.value = false;
  }
}

async function signInAdvisorBearer() {
  busy.value = true;
  errorBanner.value = "";
  try {
    const ctx = await client.authenticateWithBearer(advisorBearerInput.value);
    advisorSession.value = { name: ctx.name || ctx.sub, roles: ctx.roles };
    advisorBearerInput.value = "";
    await loadAdvisorProfiles();
    activeTab.value = "advisor";
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  } finally {
    busy.value = false;
  }
}

function signOutAdvisor() {
  client.setToken(null);
  advisorSession.value = null;
  advisorProfiles.value = [];
}

async function loadAdvisorProfiles() {
  if (!advisorSession.value) return;
  try {
    const data = await client.getJson<{ profiles: AdvisorProfileSummary[] }>("/api/domain/rivne/advisor/profiles");
    advisorProfiles.value = data.profiles;
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  }
}

async function inspectAdvisorProfile(profileId: string) {
  errorBanner.value = "";
  try {
    currentProfile.value = await client.getJson<BuildingProfile>(
      `/api/domain/rivne/profiles/${encodeURIComponent(profileId)}`,
    );
    const runsRes = await client.getJson<{ runs: ScenarioRun[] }>(
      `/api/domain/rivne/profiles/${encodeURIComponent(profileId)}/scenario-runs`,
    );
    currentRun.value = runsRes.runs[0] ?? null;
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  }
}

async function submitAdvisorPatch() {
  if (!currentProfile.value || !advisorSession.value) return;
  busy.value = true;
  errorBanner.value = "";
  try {
    let parsedVal: unknown = advisorPatchValue.value;
    if (["annual_heating_gcal", "floor_area_m2", "critical_load_kw", "floors"].includes(advisorPatchField.value)) {
      const n = Number(advisorPatchValue.value);
      if (!Number.isNaN(n)) parsedVal = n;
    } else if (advisorPatchField.value === "has_building_itp") {
      parsedVal = advisorPatchValue.value.toLowerCase() === "true";
    }
    currentProfile.value = await client.patchJson<BuildingProfile>(
      `/api/domain/rivne/profiles/${encodeURIComponent(currentProfile.value.profile_id)}`,
      {
        updates: { [advisorPatchField.value]: parsedVal },
        expected_version: currentProfile.value.version,
        note: advisorPatchNote.value,
      },
    );
    await loadAdvisorProfiles();
    statusBanner.value = `Advisor verified '${advisorPatchField.value}' -> profile v${currentProfile.value.version} (original user_reported preserved).`;
  } catch (err) {
    errorBanner.value = err instanceof Error ? err.message : String(err);
  } finally {
    busy.value = false;
  }
}

watch(locale, (val) => {
  document.documentElement.lang = val;
}, { immediate: true });

onMounted(() => {
  void fetchCatalogue();
});
</script>

<template>
  <div class="genie-shell theme-energy">
    <header class="genie-header">
      <div>
        <div class="top-badges">
          <span class="genie-badge" :class="advisorSession ? 'genie-badge-grounded' : 'genie-badge-abstained'">
            <span v-if="advisorSession" class="live-dot" aria-hidden="true" />
            {{ advisorSession ? `${t.modeAdvisor}: ${advisorSession.name}` : t.modeAnonymous }}
          </span>
          <span class="genie-badge genie-badge-grounded">DBN V.2.6-31:2021</span>
        </div>
        <h1>{{ t.title }}</h1>
        <p class="genie-subtitle">{{ t.subtitle }}</p>
      </div>
      <div class="header-controls">
        <div class="lang-pills" role="group" aria-label="Language switcher (English or Ukrainian)">
          <button
            type="button"
            class="lang-pill-btn"
            :class="{ active: locale === 'en' }"
            :aria-pressed="locale === 'en'"
            @click="locale = 'en'"
          >
            EN
          </button>
          <button
            type="button"
            class="lang-pill-btn"
            :class="{ active: locale === 'uk' }"
            :aria-pressed="locale === 'uk'"
            @click="locale = 'uk'"
          >
            UK (Українська)
          </button>
        </div>
      </div>
    </header>

    <div class="genie-banner" role="note">
      <svg width="18" height="18" viewBox="0 0 20 20" fill="none" style="flex: 0 0 auto; margin-top: 2px" aria-hidden="true">
        <path d="M10 2L3 5v5c0 4.2 3 7.8 7 9 4-1.2 7-4.8 7-9V5l-7-3z" stroke="#d97706" stroke-width="1.6" stroke-linejoin="round" />
        <path d="M10 7v4m0 2.5h.01" stroke="#b45309" stroke-width="1.8" stroke-linecap="round" />
      </svg>
      <strong>{{ t.disclaimerBanner }}</strong>
    </div>

    <section class="persona-bar genie-card" aria-label="Persona quick loaders">
      <div class="persona-head">
        <span class="persona-label">{{ t.personaBarLabel }}</span>
        <span class="persona-hint">Click any preset to build &amp; compute live DBN scenarios</span>
      </div>
      <div class="persona-grid">
        <button type="button" class="persona-tile" :disabled="busy" @click="loadPersonaAndriy">
          <span class="persona-icon" style="background: #e0f2fe; color: #0369a1" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 20 20" fill="none"><path d="M3 17V5l7-3 7 3v12M7 17v-4h6v4M7 8h1.5M11.5 8H13M7 11h1.5M11.5 11H13" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </span>
          <span class="persona-tile-text">{{ t.personaAndriy }}</span>
        </button>
        <button type="button" class="persona-tile" :disabled="busy" @click="loadPersonaIryna">
          <span class="persona-icon" style="background: #fef3c7; color: #b45309" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 20 20" fill="none"><path d="M11 2L4 11h5l-1 7 8-10h-5l0-6z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" /></svg>
          </span>
          <span class="persona-tile-text">{{ t.personaIryna }}</span>
        </button>
        <button type="button" class="persona-tile" :disabled="busy" @click="loadPersonaKindergarten">
          <span class="persona-icon" style="background: #dcfce7; color: #15803d" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 20 20" fill="none"><path d="M2 8l8-4 8 4-8 4-8-4zM5 10v5c0 1.2 2.2 2.2 5 2.2s5-1 5-2.2v-5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </span>
          <span class="persona-tile-text">{{ t.personaKindergarten }}</span>
        </button>
        <button
          type="button"
          class="persona-tile"
          :disabled="busy"
          @click="signInAdvisor('energy_advisor', 'Olena (Energy Efficiency Office)')"
        >
          <span class="persona-icon" style="background: #ede9fe; color: #6d28d9" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 20 20" fill="none"><path d="M10 2l7 3v5c0 4.2-3 7.5-7 8.8-4-1.3-7-4.6-7-8.8V5l7-3z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" /><path d="M7.5 10.2l1.8 1.8 3.4-3.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </span>
          <span class="persona-tile-text">{{ t.personaOlena }}</span>
        </button>
      </div>
    </section>

    <section v-if="runKpis" class="kpi-strip" aria-label="Active scenario metrics">
      <div class="kpi-tile" style="--kpi-accent: #0284c7">
        <span class="kpi-tile-label">Baseline Demand</span>
        <span class="kpi-tile-val">{{ runKpis.intensity }}</span>
        <span class="kpi-tile-sub">Run {{ currentRun?.run_id }}</span>
      </div>
      <div class="kpi-tile" style="--kpi-accent: #059669">
        <span class="kpi-tile-label">Best Owner Payback (w/ Grant)</span>
        <span class="kpi-tile-val">{{ runKpis.bestOwner }}</span>
        <span class="kpi-tile-sub">Energodim / co-financing</span>
      </div>
      <div class="kpi-tile" style="--kpi-accent: #d97706">
        <span class="kpi-tile-label">Municipal Fiscal Payback</span>
        <span class="kpi-tile-val">{{ runKpis.bestMuni }}</span>
        <span class="kpi-tile-sub">At real municipal cost</span>
      </div>
      <div class="kpi-tile" style="--kpi-accent: #0d9488">
        <span class="kpi-tile-label">Max CO₂ Reduction</span>
        <span class="kpi-tile-val">{{ runKpis.maxCo2 }}</span>
        <span class="kpi-tile-sub">Mid-band estimate</span>
      </div>
    </section>

    <nav class="tab-bar" role="tablist" aria-label="Rivne Energy Advisory sections">
      <button
        v-for="tabKey in (['profile', 'scenarios', 'chat', 'advisor'] as const)"
        :key="tabKey"
        type="button"
        role="tab"
        class="tab-btn"
        :class="{ active: activeTab === tabKey }"
        :aria-selected="activeTab === tabKey"
        @click="activeTab = tabKey"
      >
        {{ t.tabs[tabKey] }}
      </button>
    </nav>

    <p v-if="statusBanner" class="status-msg genie-badge genie-badge-grounded" role="status" aria-live="polite">
      {{ statusBanner }}
    </p>
    <p v-if="errorBanner" class="status-msg genie-badge genie-badge-danger" role="alert">
      {{ errorBanner }}
    </p>

    <!-- TAB 1: GUIDED BUILDING PROFILE -->
    <main v-if="activeTab === 'profile'" class="panel-stack">
      <section class="genie-card">
        <h2>{{ t.profile.heading }}</h2>
        <p class="info-note">{{ t.privacyNote }}</p>
        <p class="info-note">{{ t.opsecCtpNotice }}</p>

        <div style="margin: 10px 0 14px; padding: 10px; background: var(--genie-surface-alt); border-radius: 8px; border: 1px solid var(--genie-border)">
          <label class="field">
            <span>{{ t.profile.intakeLabel }}</span>
            <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px">
              <input
                v-model="freeTextIntake"
                type="text"
                style="flex: 1 1 200px; min-width: 0; max-width: 100%"
                :placeholder="t.profile.intakePlaceholder"
              />
              <button type="button" class="genie-btn-secondary" :disabled="busy || !freeTextIntake.trim()" @click="applyFreeTextIntake">
                {{ t.profile.intakeBtn }}
              </button>
            </div>
          </label>
        </div>

        <form class="form-grid" @submit.prevent="submitProfile(true)">
          <label class="field">
            <span>{{ t.profile.trackLabel }}</span>
            <select v-model="form.track">
              <option value="residential_hoa">Residential HOA / ОСББ (MVP)</option>
              <option value="sme_premises">SME Premises + Outage Resilience</option>
              <option value="municipal_building">Municipal Building</option>
            </select>
          </label>

          <label class="field">
            <span>{{ t.profile.legalFormLabel }}</span>
            <select v-model="form.legal_form">
              <option value="OSBB">ОСББ / OSBB (HOA)</option>
              <option value="ZhBK">ЖБК / ZhBK (Housing Cooperative)</option>
              <option value="SME">SME / МСБ</option>
              <option value="municipal">Municipal / Комунальна будівля</option>
              <option value="unregistered_hoa">Unregistered HOA / Без ОСББ</option>
            </select>
          </label>

          <label class="field">
            <span>{{ t.profile.districtLabel }}</span>
            <input v-model="form.district" type="text" :placeholder="t.profile.districtPlaceholder" />
          </label>

          <label class="field">
            <span>{{ t.profile.buildingTypeLabel }}</span>
            <select v-model="form.building_type">
              <option value="panel_multi_apartment">Panel Multi-Apartment / Панельний</option>
              <option value="brick_multi_apartment">Brick Multi-Apartment / Цегляний</option>
              <option value="bakery_premises">SME Bakery Premises / Пекарня</option>
              <option value="retail_premises">SME Retail / Крамниця чи офіс</option>
              <option value="kindergarten">Municipal Kindergarten / ДНЗ</option>
              <option value="school">Municipal School / Школа</option>
            </select>
          </label>

          <label class="field">
            <span>{{ t.profile.yearLabel }}</span>
            <input v-model.number="form.construction_year" type="number" min="1850" max="2030" />
          </label>

          <label class="field">
            <span>{{ t.profile.floorsLabel }}</span>
            <input v-model.number="form.floors" type="number" min="1" max="60" />
          </label>

          <label class="field">
            <span>{{ t.profile.areaLabel }}</span>
            <input v-model.number="form.floor_area_m2" type="number" min="10" step="10" />
          </label>

          <label class="field">
            <span>{{ t.profile.heatingLabel }}</span>
            <select v-model="form.heating_system">
              <option value="district_heating">District Heating / Централізоване опалення</option>
              <option value="individual_gas">Individual Gas / Індивідуальне газове</option>
              <option value="electric">Electric / Електричне</option>
              <option value="solid_fuel">Solid Fuel / Твердопаливне</option>
              <option value="heat_pump">Heat Pump / Тепловий насос</option>
            </select>
          </label>

          <label v-if="form.track !== 'sme_premises'" class="field">
            <span>{{ t.profile.gcalLabel }}</span>
            <input v-model.number="form.annual_heating_gcal" type="number" min="0" step="1" />
          </label>

          <label class="field">
            <span>{{ t.profile.gasLabel }}</span>
            <input v-model.number="form.annual_gas_m3" type="number" min="0" step="10" />
          </label>

          <label class="field">
            <span>{{ t.profile.elecLabel }}</span>
            <input v-model.number="form.annual_electricity_kwh" type="number" min="0" step="100" />
          </label>

          <label class="field">
            <span>{{ t.profile.seasonDaysLabel }}</span>
            <input v-model.number="form.heating_season_days_observed" type="number" min="30" max="240" />
          </label>

          <template v-if="form.track === 'sme_premises'">
            <label class="field">
              <span>{{ t.profile.criticalKwLabel }}</span>
              <input v-model.number="form.critical_load_kw" type="number" min="0" step="0.5" />
            </label>
            <label class="field">
              <span>{{ t.profile.outageHoursLabel }}</span>
              <input v-model.number="form.outage_hours_per_day" type="number" min="0" max="24" step="0.5" />
            </label>
            <label class="field">
              <span>{{ t.profile.dieselLitresLabel }}</span>
              <input v-model.number="form.diesel_generator_litres_per_month" type="number" min="0" step="10" />
            </label>
          </template>

          <div class="field-full checkbox-col">
            <label v-if="form.track !== 'sme_premises'" class="check-row">
              <input v-model="form.has_building_itp" type="checkbox" />
              <span>{{ t.profile.hasItpLabel }}</span>
            </label>
            <label v-if="form.track !== 'sme_premises'" class="check-row">
              <input v-model="form.connected_to_municipal_ctp" type="checkbox" />
              <span>{{ t.profile.connectedCtpLabel }}</span>
            </label>
            <label v-if="form.track === 'sme_premises'" class="check-row warn-check">
              <input v-model="form.include_industrial_process_audit" type="checkbox" />
              <span>{{ t.profile.smeProcessGuardLabel }}</span>
            </label>
          </div>

          <fieldset class="field-full comfort-box">
            <legend>{{ t.profile.comfortLabel }}</legend>
            <div class="comfort-grid">
              <label v-for="(label, key) in t.comfortOptions" :key="key" class="check-row">
                <input
                  type="checkbox"
                  :checked="form.comfort_concerns.includes(key)"
                  @change="toggleComfort(key)"
                />
                <span>{{ label }}</span>
              </label>
            </div>
          </fieldset>

          <div class="field-full action-row">
            <button type="submit" class="genie-btn" :disabled="busy">
              {{ t.profile.createAndRunBtn }}
            </button>
            <button type="button" class="genie-btn-secondary" :disabled="busy" @click="submitProfile(false)">
              {{ t.profile.createBtn }}
            </button>
          </div>
        </form>
      </section>

      <section v-if="currentProfile" class="genie-card">
        <div class="section-head">
          <h3>{{ t.profile.provenanceHeading }}</h3>
          <span class="genie-badge genie-badge-grounded">
            {{ t.profile.completenessLabel }}: {{ currentProfile.completeness_score }}% · v{{ currentProfile.version }}
          </span>
        </div>

        <div class="progress-track" role="progressbar" :aria-valuenow="currentProfile.completeness_score" aria-valuemin="0" aria-valuemax="100">
          <div class="progress-fill" :style="{ width: `${currentProfile.completeness_score}%` }" />
        </div>

        <p v-if="currentProfile.missing_fields.length" class="warn-line">
          <strong>{{ t.profile.missingFieldsLabel }}:</strong> {{ currentProfile.missing_fields.join(", ") }}
        </p>

        <ul v-if="currentProfile.scope_notices.length" class="notice-list">
          <li v-for="notice in currentProfile.scope_notices" :key="notice">{{ notice }}</li>
        </ul>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>{{ t.profile.colField }}</th>
                <th>{{ t.profile.colEffectiveValue }}</th>
                <th>{{ t.profile.colProvenance }}</th>
                <th>{{ t.profile.colUserValue }}</th>
                <th>{{ t.profile.colAdvisorNote }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(rec, key) in currentProfile.fields" :key="key">
                <td><code>{{ key }}</code></td>
                <td><strong>{{ rec.value }}</strong></td>
                <td>
                  <span class="genie-badge" :class="rec.provenance === 'advisor_verified' || rec.provenance === 'verified_municipal_record' ? 'genie-badge-grounded' : 'genie-badge-abstained'">
                    {{ t.provenanceLabels[rec.provenance] ?? rec.provenance }}
                  </span>
                </td>
                <td>{{ rec.user_reported_value ?? "—" }}</td>
                <td>{{ rec.advisor_note ?? "—" }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </main>

    <!-- TAB 2: SCENARIO COMPARISON & PDF/MD/JSON REPORT -->
    <main v-else-if="activeTab === 'scenarios'" class="panel-stack">
      <section class="genie-card">
        <h2>{{ t.scenarios.heading }}</h2>
        <p v-if="!currentProfile" class="info-note">{{ t.scenarios.noProfileHint }}</p>

        <div v-else class="scenario-controls">
          <label class="field">
            <span>{{ t.scenarios.asOfLabel }}</span>
            <input v-model="scenarioAsOf" type="date" />
          </label>
          <label class="check-row">
            <input v-model="includeGrants" type="checkbox" :disabled="busy" @change="onIncludeGrantsToggle" />
            <span>{{ t.scenarios.includeGrantsLabel }}</span>
          </label>
          <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center">
            <span style="font-size: 0.85rem; font-weight: 600">{{ t.scenarios.grantSensitivityLabel }}</span>
            <button
              v-for="opt in [
                { label: t.scenarios.grantAuto, val: null },
                { label: '0%', val: 0.0 },
                { label: '40%', val: 0.4 },
                { label: '50%', val: 0.5 },
                { label: '70%', val: 0.7 },
              ]"
              :key="opt.label"
              type="button"
              class="genie-chip"
              :style="grantShareOverride === opt.val ? 'background: var(--genie-primary); color: var(--genie-primary-text)' : ''"
              :disabled="busy"
              @click="setGrantSensitivity(opt.val)"
            >
              {{ opt.label }}
            </button>
          </div>
          <button type="button" class="genie-btn" :disabled="busy" @click="runScenarios">
            {{ t.scenarios.runBtn }}
          </button>
        </div>

        <div v-if="isRunStale" class="stale-box" role="alert">
          <p><strong>{{ t.scenarios.staleWarning }}</strong></p>
          <div class="action-row">
            <button type="button" class="genie-btn" :disabled="busy" @click="runScenarios">
              {{ t.scenarios.runBtn }}
            </button>
            <button type="button" class="genie-btn-secondary" @click="downloadReport('pdf', true)">
              {{ t.scenarios.allowStaleExport }} (PDF)
            </button>
          </div>
        </div>
      </section>

      <template v-if="currentRun">
        <section class="genie-card">
          <div class="section-head">
            <h3>{{ t.scenarios.baselineHeading }}</h3>
            <span class="mono-meta">
              {{ currentRun.run_id }} · v{{ currentRun.profile_version }} · {{ currentRun.catalogue_version }}
            </span>
          </div>
          <p>{{ currentRun.baseline_summary.baseline_basis }}</p>
          <p v-if="currentRun.catalogue_staleness_notice" class="warn-line">
            {{ currentRun.catalogue_staleness_notice }}
          </p>
          <div
            v-if="currentRun.data_quality_warnings && currentRun.data_quality_warnings.length"
            class="warn-line"
            role="alert"
            style="margin-bottom: 10px"
          >
            <strong>{{ t.scenarios.dataQualityHeading }}:</strong>
            <ul style="margin: 4px 0 0; padding-left: 18px">
              <li v-for="w in currentRun.data_quality_warnings" :key="w">{{ w }}</li>
            </ul>
          </div>
          <div class="action-row">
            <button type="button" class="genie-btn" @click="downloadReport('pdf', false)">
              {{ t.scenarios.downloadPdf }}
            </button>
            <button type="button" class="genie-btn-secondary" @click="downloadReport('md', false)">
              {{ t.scenarios.downloadMd }}
            </button>
            <button type="button" class="genie-btn-secondary" @click="downloadReport('json', false)">
              {{ t.scenarios.downloadJson }}
            </button>
          </div>
        </section>

        <section class="genie-card" :aria-label="t.scenarios.chartHeading">
          <h3>{{ t.scenarios.chartHeading }}</h3>
          <p class="info-note">
            {{
              isHeatTariffRun
                ? `${t.scenarios.chartLegendHeatPrefix} ${actualMunicipalHeatTariff} ${t.scenarios.chartLegendHeatSuffix}`
                : t.scenarios.chartLegendSme
            }}
          </p>
          <svg
            :viewBox="`0 0 760 ${currentRun.scenarios.length * 88 + 38}`"
            class="payback-svg"
            role="img"
            :aria-label="t.scenarios.chartHeading"
          >
            <rect width="760" :height="currentRun.scenarios.length * 88 + 38" rx="12" fill="#f8fafc" stroke="#e2e8f0" />
            <g v-for="yr in [0, 5, 10, 15, 20, 25, 30]" :key="yr">
              <line
                :x1="215 + paybackBarWidth(yr)"
                y1="26"
                :x2="215 + paybackBarWidth(yr)"
                :y2="currentRun.scenarios.length * 88 + 22"
                stroke="#e2e8f0"
                stroke-width="1"
              />
              <text
                :x="215 + paybackBarWidth(yr)"
                y="18"
                text-anchor="middle"
                font-size="10"
                font-weight="600"
                fill="#64748b"
              >
                {{ yr }}y
              </text>
            </g>
            <g v-for="(sc, idx) in currentRun.scenarios" :key="sc.scenario_id" :transform="`translate(0, ${28 + idx * 88})`">
              <rect x="8" y="2" width="744" height="80" rx="8" fill="#ffffff" stroke="#e2e8f0" />
              <text x="18" y="20" font-size="11.5" font-weight="700" fill="#0f172a">
                {{ (locale === "uk" ? sc.title_uk : sc.title_en).slice(0, 62) }} ({{ sc.measure_lifetime_years }}y)
              </text>
              <line
                :x1="215 + paybackBarWidth(sc.measure_lifetime_years)"
                y1="26"
                :x2="215 + paybackBarWidth(sc.measure_lifetime_years)"
                y2="76"
                stroke="#475569"
                stroke-width="1.5"
                stroke-dasharray="4 3"
              />
              <text x="18" y="39" font-size="10" font-weight="600" fill="#991b1b">{{ t.scenarios.barOwnerGross }}</text>
              <rect x="215" y="28" :width="paybackBarWidth(sc.owner_payback_years.mid_years)" height="13" rx="4" class="anim-bar" :fill="sc.owner_payback_years.mid_years === null ? '#dc2626' : '#f43f5e'">
                <title>{{ sc.owner_payback_years.basis }}</title>
              </rect>
              <text :x="222 + paybackBarWidth(sc.owner_payback_years.mid_years)" y="39" font-size="10.5" font-weight="700" fill="#0f172a">{{ sc.owner_payback_years.display_mid }}</text>

              <text x="18" y="56" font-size="10" font-weight="600" fill="#0369a1">{{ t.scenarios.barOwnerGrant }}</text>
              <rect x="215" y="45" :width="paybackBarWidth(sc.owner_payback_after_grant_years.mid_years)" height="13" rx="4" class="anim-bar" fill="#0284c7">
                <title>{{ sc.owner_payback_after_grant_years.basis }}</title>
              </rect>
              <text :x="222 + paybackBarWidth(sc.owner_payback_after_grant_years.mid_years)" y="56" font-size="10.5" font-weight="700" fill="#0f172a">{{ sc.owner_payback_after_grant_years.display_mid }}</text>

              <text x="18" y="73" font-size="10" font-weight="600" fill="#047857">{{ t.scenarios.barMunicipalFiscal }}</text>
              <rect x="215" y="62" :width="paybackBarWidth(sc.municipal_fiscal_payback_years.mid_years)" height="13" rx="4" class="anim-bar" fill="#059669">
                <title>{{ sc.municipal_fiscal_payback_years.basis }}</title>
              </rect>
              <text :x="222 + paybackBarWidth(sc.municipal_fiscal_payback_years.mid_years)" y="73" font-size="10.5" font-weight="700" fill="#0f172a">{{ sc.municipal_fiscal_payback_years.display_mid }}</text>
            </g>
          </svg>
        </section>

        <section class="scenario-grid" aria-label="Deterministic scenario comparison cards">
          <article v-for="sc in currentRun.scenarios" :key="sc.scenario_id" class="genie-card scenario-card">
            <h3>{{ locale === "uk" ? sc.title_uk : sc.title_en }}</h3>
            <p class="mono-meta">{{ t.scenarios.lifetimeLabel }}: {{ sc.measure_lifetime_years }} yr · {{ t.scenarios.grantLabel }}: {{ Math.round(sc.indicative_grant_share * 100) }}%</p>

            <dl class="metric-list">
              <div>
                <dt>{{ t.scenarios.grossCapex }}</dt>
                <dd>{{ fmtRange(sc.capex_uah) }} UAH</dd>
              </div>
              <div>
                <dt>{{ t.scenarios.netCapex }}</dt>
                <dd>{{ fmtRange(sc.net_capex_after_grant_uah) }} UAH</dd>
              </div>
              <div>
                <dt>{{ t.scenarios.annualSavings }}</dt>
                <dd>
                  {{ fmtRange(sc.annual_energy_savings_kwh) }} kWh
                  <span v-if="sc.annual_heating_savings_gcal.mid > 0">
                    ({{ sc.annual_heating_savings_gcal.mid.toFixed(1) }} Gcal)
                  </span>
                </dd>
              </div>
              <div>
                <dt>{{ t.scenarios.co2Cut }}</dt>
                <dd>{{ sc.annual_co2_reduction_tonnes.low.toFixed(1) }} / {{ sc.annual_co2_reduction_tonnes.mid.toFixed(1) }} / {{ sc.annual_co2_reduction_tonnes.high.toFixed(1) }} t/yr</dd>
              </div>
              <div v-if="sc.outage_autonomy_hours">
                <dt>{{ t.scenarios.autonomy }}</dt>
                <dd>{{ sc.outage_autonomy_hours.low.toFixed(1) }} / {{ sc.outage_autonomy_hours.mid.toFixed(1) }} / {{ sc.outage_autonomy_hours.high.toFixed(1) }} h</dd>
              </div>
            </dl>

            <div class="payback-panel">
              <div class="payback-row">
                <strong>{{ t.scenarios.ownerPaybackGross }}:</strong>
                <span :class="{ 'warn-text': sc.owner_payback_years.exceeds_lifetime }">
                  {{ fmtPayback(sc.owner_payback_years) }}
                </span>
              </div>
              <div class="payback-row">
                <strong>{{ t.scenarios.ownerPaybackGrant }}:</strong>
                <span :class="{ 'warn-text': sc.owner_payback_after_grant_years.exceeds_lifetime }">
                  {{ fmtPayback(sc.owner_payback_after_grant_years) }}
                </span>
              </div>
              <div class="payback-row municipal-row">
                <strong>{{ t.scenarios.municipalPayback }}:</strong>
                <span>{{ fmtPayback(sc.municipal_fiscal_payback_years) }}</span>
                <small class="mono-meta" style="margin: 0">{{ sc.municipal_fiscal_payback_years.basis }}</small>
              </div>
            </div>

            <div v-if="sc.heat_balance_breakdown" class="hb-box">
              <strong>{{ t.scenarios.heatBalanceHeading }}</strong>
              <div class="mono-meta" style="margin: 3px 0">
                {{ sc.heat_balance_breakdown.method }}
              </div>
              <div class="hb-line">
                <span>{{ t.scenarios.heatBalanceBeforeAfter }}:</span>
                <strong>
                  {{ sc.heat_balance_breakdown.specific_heat_before_kwh_m2 }} ->
                  {{ sc.heat_balance_breakdown.specific_heat_after_kwh_m2 }} kWh/m²·yr
                </strong>
              </div>
              <div class="hb-meter" aria-hidden="true">
                <div
                  class="hb-meter-after"
                  :style="{
                    width: `${Math.max(10, Math.min(100, Math.round((sc.heat_balance_breakdown.specific_heat_after_kwh_m2 / Math.max(1, sc.heat_balance_breakdown.specific_heat_before_kwh_m2)) * 100)))}%`,
                  }"
                />
              </div>
              <div class="hb-deltas">
                <span v-if="sc.heat_balance_breakdown.wall_delta_kwh">
                  {{ t.scenarios.heatBalanceWall }}: {{ fmtNum(sc.heat_balance_breakdown.wall_delta_kwh) }} kWh
                </span>
                <span v-if="sc.heat_balance_breakdown.roof_delta_kwh">
                  {{ t.scenarios.heatBalanceRoof }}: {{ fmtNum(sc.heat_balance_breakdown.roof_delta_kwh) }} kWh
                </span>
                <span v-if="sc.heat_balance_breakdown.windows_delta_kwh">
                  {{ t.scenarios.heatBalanceWindows }}: {{ fmtNum(sc.heat_balance_breakdown.windows_delta_kwh) }} kWh
                </span>
                <span v-if="sc.heat_balance_breakdown.itp_delta_kwh">
                  {{ t.scenarios.heatBalanceItp }}: {{ fmtNum(sc.heat_balance_breakdown.itp_delta_kwh) }} kWh
                </span>
                <span v-if="sc.heat_balance_breakdown.capped_savings_kwh !== undefined">
                  {{ t.scenarios.heatBalanceCapped }}: {{ fmtNum(sc.heat_balance_breakdown.capped_savings_kwh) }} kWh
                </span>
              </div>
              <div v-if="sc.heat_balance_breakdown.geometry_basis" class="mono-meta" style="margin: 4px 0 0">
                {{ sc.heat_balance_breakdown.geometry_basis }}
              </div>
            </div>

            <p class="elig-note">
              {{ locale === "uk" && sc.legal_form_eligibility_note_uk ? sc.legal_form_eligibility_note_uk : sc.legal_form_eligibility_note }}
            </p>
          </article>
        </section>
      </template>
    </main>

    <!-- TAB 3: GENIE.AI ADVISORY CHAT & DATED FINANCING CATALOGUE -->
    <main v-else-if="activeTab === 'chat'" class="panel-stack">
      <section>
        <h2>{{ t.chat.heading }}</h2>
        <GenieChatPanel
          :client="client"
          :language="locale"
          :profile-id="currentProfile?.profile_id"
          :extra-headers="authOrCapHeaders()"
          :placeholder="t.chat.placeholder"
          :suggested-prompts="t.chat.suggestedPrompts"
          :footer-note="t.chat.footerNote"
          :labels="t.chatLabels"
        />
      </section>

      <section v-if="catalogue" class="genie-card">
        <div class="section-head">
          <h2>{{ t.chat.catalogueHeading }}</h2>
          <span class="genie-badge" :class="catalogue.stale_warning ? 'genie-badge-danger' : 'genie-badge-grounded'">
            {{ catalogue.catalogue_version }} · {{ catalogue.validation_status }}
          </span>
        </div>

        <div class="scenario-controls">
          <label class="field">
            <span>{{ t.chat.catalogueDateLabel }}</span>
            <input v-model="catalogueAsOf" type="date" />
          </label>
          <button type="button" class="genie-btn-secondary" @click="fetchCatalogue">
            {{ t.chat.refreshCatalogueBtn }}
          </button>
        </div>

        <p v-if="catalogue.staleness_notice" class="warn-line">{{ catalogue.staleness_notice }}</p>

        <h3>{{ t.chat.conversionsHeading }}</h3>
        <p class="mono-meta">
          1 Gcal = {{ catalogue.conversions_and_tariffs.gcal_to_mwh }} MWh ·
          Gas = {{ catalogue.conversions_and_tariffs.natural_gas_kwh_per_m3 }} kWh/m³ ·
          Diesel = {{ catalogue.conversions_and_tariffs.diesel_generator_kwh_per_litre }} kWh/L ·
          Regulated heat = {{ catalogue.conversions_and_tariffs.tariffs_uah.district_heating_regulated_per_gcal }} UAH/Gcal ·
          Actual municipal heat cost = {{ catalogue.conversions_and_tariffs.tariffs_uah.district_heating_actual_municipal_cost_per_gcal }} UAH/Gcal
        </p>

        <h3>{{ t.chat.measuresHeading }}</h3>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Measure</th>
                <th>Low / Mid / High</th>
                <th>Unit</th>
                <th>Life</th>
                <th>Standard / Limitations</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="m in catalogue.measures" :key="m.measure_id">
                <td><strong>{{ locale === "uk" ? m.name_uk : m.name_en }}</strong></td>
                <td>{{ fmtRange(m.unit_cost_uah) }}</td>
                <td><code>{{ m.units }}</code></td>
                <td>{{ m.lifetime_years }} yr</td>
                <td>{{ m.standard_ref }} — {{ m.limitations }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <h3>{{ t.chat.financingHeading }}</h3>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Programme</th>
                <th>Eligible Legal Forms</th>
                <th>Indicative Share</th>
                <th>Dated Notes & Limitations</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="f in catalogue.financing_programmes" :key="f.programme_id">
                <td><strong>{{ locale === "uk" ? f.name_uk : f.name_en }}</strong></td>
                <td><code>{{ f.eligible_legal_forms.join(", ") }}</code></td>
                <td>{{ Math.round(f.indicative_grant_share * 100) }}%</td>
                <td>{{ f.limitations }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </main>

    <!-- TAB 4: ASSISTED-USE ADVISOR PANEL -->
    <main v-else class="panel-stack">
      <section class="genie-card">
        <h2>{{ t.advisor.heading }}</h2>
        <p>{{ t.advisor.intro }}</p>

        <div class="action-row">
          <button
            type="button"
            class="genie-btn"
            :disabled="busy"
            @click="signInAdvisor('energy_advisor', 'Olena (Energy Efficiency Office)')"
          >
            {{ t.advisor.signInOlena }}
          </button>
          <button
            type="button"
            class="genie-btn-secondary"
            :disabled="busy"
            @click="signInAdvisor('municipal_energy_manager', 'Municipal Energy Manager')"
          >
            {{ t.advisor.signInManager }}
          </button>
          <button v-if="advisorSession" type="button" class="genie-btn-secondary" @click="signOutAdvisor">
            {{ t.advisor.signOut }}
          </button>
        </div>

        <div class="action-row" style="margin-top: 0.65rem">
          <input
            v-model="advisorBearerInput"
            type="password"
            :placeholder="t.advisor.oidcPlaceholder"
            :aria-label="t.advisor.oidcPlaceholder"
            class="oidc-input"
          />
          <button type="button" class="genie-btn-secondary" :disabled="busy" @click="signInAdvisorBearer">
            {{ t.advisor.oidcSignInAction }}
          </button>
        </div>

        <p v-if="!advisorSession" class="warn-line">{{ t.advisor.noAuthWarning }}</p>
        <p v-else class="info-note">
          <strong>{{ t.advisor.signedInAs }}</strong> {{ advisorSession.name }} ({{ advisorSession.roles.join(", ") }})
        </p>
      </section>

      <template v-if="advisorSession">
        <section class="genie-card">
          <div class="section-head">
            <h3>{{ t.advisor.profilesHeading }}</h3>
            <button type="button" class="genie-btn-secondary" @click="loadAdvisorProfiles">
              {{ t.advisor.refreshList }}
            </button>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>{{ t.advisor.colProfileId }}</th>
                  <th>{{ t.advisor.colTrackLegal }}</th>
                  <th>{{ t.advisor.colDistrict }}</th>
                  <th>{{ t.advisor.colCompleteness }}</th>
                  <th>{{ t.advisor.colVersion }}</th>
                  <th>{{ t.advisor.colAction }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in advisorProfiles" :key="p.profile_id">
                  <td><code>{{ p.profile_id }}</code></td>
                  <td>{{ p.track }} / {{ p.legal_form ?? "—" }}</td>
                  <td>{{ p.district ?? "—" }}</td>
                  <td>{{ p.completeness_score }}%</td>
                  <td>v{{ p.version }}</td>
                  <td>
                    <button type="button" class="genie-chip" @click="inspectAdvisorProfile(p.profile_id)">
                      {{ t.advisor.inspectBtn }}
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section v-if="currentProfile" class="genie-card">
          <h3>{{ t.advisor.verifyHeading }} — <code>{{ currentProfile.profile_id }}</code> (v{{ currentProfile.version }})</h3>
          <form class="form-grid" @submit.prevent="submitAdvisorPatch">
            <label class="field">
              <span>{{ t.advisor.selectField }}</span>
              <select v-model="advisorPatchField">
                <option value="annual_heating_gcal">annual_heating_gcal</option>
                <option value="floor_area_m2">floor_area_m2</option>
                <option value="heating_system">heating_system</option>
                <option value="legal_form">legal_form</option>
                <option value="has_building_itp">has_building_itp</option>
                <option value="critical_load_kw">critical_load_kw</option>
              </select>
            </label>
            <label class="field">
              <span>{{ t.advisor.verifiedValueLabel }}</span>
              <input v-model="advisorPatchValue" type="text" required />
            </label>
            <label class="field field-full">
              <span>{{ t.advisor.noteLabel }}</span>
              <input v-model="advisorPatchNote" type="text" :placeholder="t.advisor.notePlaceholder" required />
            </label>
            <div class="field-full action-row">
              <button type="submit" class="genie-btn" :disabled="busy">{{ t.advisor.submitPatch }}</button>
              <button type="button" class="genie-btn-secondary" @click="activeTab = 'scenarios'">
                {{ t.tabs.scenarios }}
              </button>
            </div>
          </form>

          <div v-if="currentProfile.advisor_notes.length" class="audit-box">
            <h4>{{ t.advisor.auditTrailHeading }}</h4>
            <ul>
              <li v-for="(item, idx) in currentProfile.advisor_notes" :key="idx">
                <strong>v{{ item.resulting_version }}</strong> ({{ item.actor_name }}):
                <code>{{ item.fields_updated.join(", ") }}</code> — {{ item.note }}
              </li>
            </ul>
          </div>
        </section>
      </template>
    </main>

    <footer class="genie-footer">{{ t.footerText }}</footer>
  </div>
</template>

<style scoped>
.top-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
}
.header-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}
.persona-bar {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 16px;
}
.persona-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
}
.persona-label {
  font-weight: 750;
  font-size: 0.92rem;
  color: var(--genie-text);
}
.persona-hint {
  font-size: 0.82rem;
  color: var(--genie-text-muted);
}
.persona-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(215px, 1fr));
  gap: 10px;
}
.persona-tile {
  display: flex;
  align-items: center;
  gap: 11px;
  text-align: left;
  background: var(--genie-surface-alt);
  border: 1px solid var(--genie-border-soft);
  border-radius: 12px;
  padding: 11px 13px;
  color: var(--genie-text);
  font-size: 0.87rem;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease, background 0.16s ease;
}
.persona-tile:hover:not(:disabled) {
  transform: translateY(-2px);
  background: #ffffff;
  border-color: var(--genie-primary);
  box-shadow: var(--genie-shadow-md);
}
.persona-tile:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.persona-icon {
  width: 36px;
  height: 36px;
  flex: 0 0 auto;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.persona-tile-text {
  line-height: 1.32;
}
.payback-svg {
  width: 100%;
  max-width: 780px;
  height: auto;
  display: block;
}
.anim-bar {
  transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1);
}
.hb-meter {
  height: 8px;
  background: #fee2e2;
  border-radius: 999px;
  overflow: hidden;
  margin: 6px 0 8px;
}
.hb-meter-after {
  height: 100%;
  background: linear-gradient(90deg, #059669 0%, #0d9488 100%);
  border-radius: 999px;
  transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1);
}
.status-msg {
  display: block;
  margin: 0 0 12px;
  padding: 8px 12px;
  border-radius: 8px;
}
.panel-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.info-note {
  margin: 6px 0 10px;
  color: var(--genie-text-muted);
  font-size: 0.94rem;
}
.warn-line {
  background: var(--genie-warn-bg);
  color: var(--genie-warn-text);
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 0.92rem;
}
.stale-box {
  margin-top: 12px;
  background: var(--genie-danger-bg);
  color: var(--genie-danger-text);
  border: 1px solid #e6a9a3;
  border-radius: 8px;
  padding: 12px;
}
.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(240px, 100%), 1fr));
  gap: 12px;
  margin-top: 12px;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 0.92rem;
  font-weight: 600;
}
.field input,
.field select {
  padding: 9px 10px;
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  font-size: 1rem;
  background: var(--genie-surface);
  color: var(--genie-text);
}
.field-full {
  grid-column: 1 / -1;
}
.checkbox-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.check-row {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
  cursor: pointer;
}
.warn-check {
  color: var(--genie-danger-text);
}
.comfort-box {
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  padding: 10px 12px;
}
.comfort-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 8px;
}
.action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 8px;
}
.section-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}
.progress-track {
  height: 10px;
  background: var(--genie-surface-alt);
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 10px;
}
.progress-fill {
  height: 100%;
  background: var(--genie-primary);
}
.notice-list {
  margin: 8px 0;
  padding-left: 20px;
  color: var(--genie-warn-text);
}
.scenario-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 14px;
  margin-top: 8px;
}
.scenario-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr));
  gap: 14px;
}
.scenario-card h3 {
  margin: 0 0 4px;
  font-size: 1.05rem;
}
.mono-meta {
  font-family: var(--genie-mono);
  font-size: 0.84rem;
  color: var(--genie-text-muted);
  margin: 0 0 10px;
}
.metric-list {
  margin: 0 0 12px;
  display: grid;
  gap: 6px;
}
.metric-list dt {
  font-size: 0.84rem;
  color: var(--genie-text-muted);
}
.metric-list dd {
  margin: 0;
  font-weight: 700;
}
.payback-panel {
  background: var(--genie-surface-alt);
  border-radius: 8px;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 0.9rem;
}
.payback-row {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.municipal-row {
  border-top: 1px solid var(--genie-border);
  padding-top: 6px;
  color: var(--genie-primary);
}
.warn-text {
  color: var(--genie-warn-text);
  font-weight: 700;
}
.elig-note {
  margin: 10px 0 0;
  font-size: 0.88rem;
  color: var(--genie-text-muted);
}
.audit-box {
  margin-top: 14px;
  padding-top: 10px;
  border-top: 1px solid var(--genie-border);
}
.hb-box {
  margin-top: 10px;
  padding: 9px 10px;
  background: var(--genie-surface-alt);
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  font-size: 0.86rem;
}
.hb-line {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 6px;
  margin: 4px 0;
}
.hb-deltas {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 0.82rem;
  color: var(--genie-text-muted);
}
.oidc-input {
  flex: 1 1 220px;
  min-width: 0;
  max-width: 100%;
  padding: 0.45rem 0.65rem;
  border-radius: 8px;
  border: 1px solid var(--genie-border);
}
@media (max-width: 720px) {
  .tab-btn {
    flex: 1 1 100%;
    text-align: left;
  }
  .scenario-controls {
    flex-direction: column;
    align-items: stretch;
  }
  .comfort-grid {
    grid-template-columns: 1fr;
  }
}
</style>
