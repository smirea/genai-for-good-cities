// SPDX-License-Identifier: Apache-2.0
import { createToaster, errorText, GenieBffClient } from "@genai-cities/genie-ui";
import { computed, reactive, watch } from "vue";
import { triggeredRule as localizedRule } from "./content-i18n.ts";
import { LOCALES, type PristinaLocale } from "./locales.ts";
import type {
  BusStop,
  CorridorNeighborhood,
  DispositionRecord,
  EvidenceChunk,
  FeedbackCell,
  FeedbackDashboard,
  FlagRevision,
  Role,
  RouteFlag,
  RouteProfile,
  RouteSummary,
  SnapshotDiff,
  SnapshotMeta,
  SpatialCorridors,
  Thresholds,
  ViewId,
} from "./types.ts";
import { UI_COPY } from "./ui-copy.ts";

const API = "/api/domain/pristina";
const BASELINE_SNAPSHOT = "2026-10-w4";
const CURRENT_SNAPSHOT = "2026-11-w4";

export const ROUTE_COLORS: Record<string, string> = {
  "1": "#38bdf8",
  "1A": "#818cf8",
  "3": "#f43f5e",
  "3B": "#fb923c",
  "3C": "#c084fc",
  "4": "#94a3b8",
  "7C": "#2dd4bf",
};

export const DEFAULT_THRESHOLDS: Thresholds = {
  threshold_profile_version: "placeholder-v1.0",
  threshold_profile_status: "placeholder_not_municipal_policy",
  max_headway_variance_pct: 25,
  max_peak_delay_min: 8,
  min_route_complaints_30d: 15,
  max_gps_age_hours: 72,
  min_gps_coverage_pct: 50,
  catchment_walk_radius_m: 500,
  min_edge_complaints_30d: 12,
};

export const client = new GenieBffClient("");
export const toaster = createToaster();

const LOCALE_KEY = "pristina.locale";

function storedLocale(): PristinaLocale {
  try {
    const saved = localStorage.getItem(LOCALE_KEY);
    if (saved && saved in LOCALES) return saved as PristinaLocale;
  } catch {
    // Storage can be unavailable (private mode); the default stays English.
  }
  return "en";
}

export const state = reactive({
  locale: storedLocale(),
  view: "corridors" as ViewId,
  role: "mobility_planner" as Role,
  actor: null as { name: string; roles: string[] } | null,
  authError: "",
  authBusy: false,
  snapshotId: CURRENT_SNAPSHOT,
  snapshots: [] as SnapshotMeta[],
  routes: [] as RouteSummary[],
  selectedRouteId: "3",
  profile: null as RouteProfile | null,
  profileLoading: false,
  spatial: null as SpatialCorridors | null,
  catchmentM: 500,
  diff: null as SnapshotDiff | null,
  flags: [] as RouteFlag[],
  flagsPersisted: true,
  flagsLoading: false,
  evaluating: false,
  selectedFlagId: null as string | null,
  thresholds: { ...DEFAULT_THRESHOLDS } as Thresholds,
  drafts: {} as Record<string, { status: string; note: string; busy: boolean; error: string }>,
  revisions: {} as Record<string, FlagRevision[]>,
  selectedRevision: {} as Record<string, string>,
  evidence: { open: false, docId: "", name: "", loading: false, chunks: [] as EvidenceChunk[], error: "", view: "both" as "both" | "en" | "orig" },
  docTitles: {} as Record<string, string>,
  previewCount: null as number | null,
  previewBusy: false,
  feedback: null as FeedbackDashboard | null,
  includePermitting: false,
});

export const t = computed(() => LOCALES[state.locale]);
export const ui = computed(() => UI_COPY[state.locale]);
export const isPlanner = computed(() => Boolean(state.actor?.roles.includes("mobility_planner")));
export const previewOnly = computed(() => !isPlanner.value || !state.flagsPersisted);
export const chatCategories = computed(() => (state.includePermitting ? ["transit", "permitting"] : ["transit"]));
export const selectedFlag = computed(() => state.flags.find((f) => f.flag_id === state.selectedFlagId) ?? null);
export const selectedRoute = computed(() => state.routes.find((r) => r.route_id === state.selectedRouteId) ?? null);

export function routeColor(routeId: string): string {
  return ROUTE_COLORS[routeId] ?? "#94a3b8";
}

export function routeName(r: Pick<RouteSummary, "route_name_sq" | "route_name_sr_cyrl" | "route_name_sr_latn" | "route_name_en">): string {
  if (state.locale === "sq") return r.route_name_sq;
  if (state.locale === "sr") return r.route_name_sr_cyrl;
  return r.route_name_en;
}

export function stopName(s: BusStop): string {
  if (state.locale === "sq") return s.name_sq;
  if (state.locale === "sr") return `${s.name_sr_cyrl} (${s.name_sr_latn})`;
  return s.name_en;
}

export function stopShortName(s: BusStop): string {
  const full = state.locale === "sq" ? s.name_sq : state.locale === "sr" ? s.name_sr_cyrl : s.name_en;
  return (full.split(" — ")[0] ?? full)
    .split(" / ")[0]!
    .replace(/\s*\([^)]*\)/g, "")
    .trim();
}

export function neighborhoodName(n: Pick<CorridorNeighborhood, "name_sq" | "name_sr_cyrl">): string {
  const full = state.locale === "sr" ? n.name_sr_cyrl : n.name_sq;
  return full.split(" — ")[0] ?? full;
}

export function themeLabel(cell: FeedbackCell): string {
  if (state.locale === "sq") return cell.theme_label_sq;
  if (state.locale === "sr") return cell.theme_label_sr;
  return cell.theme_label_en;
}

export function flagLocationLong(flag: RouteFlag): string {
  if (flag.location_type === "route") {
    const route = state.routes.find((r) => r.route_id === flag.location_id);
    return route ? routeName(route) : flag.location_label;
  }
  const n = state.spatial?.neighborhoods.find((x) => x.neighborhood_id === flag.location_id);
  if (!n) return flag.location_label;
  if (state.locale === "sr") return n.name_sr_cyrl;
  if (state.locale === "en") return n.name_en ?? n.name_sq;
  return n.name_sq;
}

export function flagRuleText(flag: RouteFlag): string {
  const u = ui.value;
  return localizedRule(flag, state.locale, { h: u.hours, min: u.minutes, m: u.meters });
}

export function docTitle(docId: string): string {
  const name = state.docTitles[docId];
  return name ? name.replace(/\s*\(Synthetic[^)]*\)\s*$/, "") : docId;
}

export function roleName(role: string): string {
  if (role === "mobility_planner") return ui.value.plannerShort;
  if (role === "mobility_analyst") return ui.value.analystShort;
  return role;
}

export function flagLocationShort(flag: RouteFlag): string {
  if (flag.location_type === "route") return `${t.value.profiles.linePrefix} ${flag.location_id}`;
  const n = state.spatial?.neighborhoods.find((x) => x.neighborhood_id === flag.location_id);
  if (n) return neighborhoodName(n);
  return flag.location_label.split(" / ")[0] ?? flag.location_label;
}

export function flagTone(flagType: string): "danger" | "warn" | "accent" {
  if (flagType === "insufficient_evidence") return "danger";
  if (flagType === "demand_mismatch" || flagType === "coverage_concern_demand_unknown") return "warn";
  return "accent";
}

export function flagIcon(flagType: string): string {
  switch (flagType) {
    case "headway_variance":
      return "clock";
    case "peak_delay":
      return "gauge";
    case "complaint_surge":
      return "users";
    case "insufficient_evidence":
      return "alert";
    default:
      return "target";
  }
}

export interface FlagMetric {
  label: string;
  value: number | null;
  threshold: number | null;
  unit: string;
  direction: "max" | "min";
  digits: number;
  trigger?: boolean;
}

function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

export function flagMetrics(flag: RouteFlag): FlagMetric[] {
  const m = flag.metrics;
  const p = t.value.profiles;
  const u = ui.value;
  const pct = "%";
  const min = ` ${u.minutes}`;
  const h = ` ${u.hours}`;
  const meters = ` ${u.meters}`;
  switch (flag.flag_type) {
    case "headway_variance":
      return [
        { label: p.headwayVariance, value: num(m.headway_variance_pct), threshold: num(m.threshold_max_headway_variance_pct), unit: pct, direction: "max", digits: 1 },
        { label: u.gpsCoverage, value: num(m.gps_coverage_pct), threshold: state.thresholds.min_gps_coverage_pct, unit: pct, direction: "min", digits: 1 },
      ];
    case "peak_delay":
      return [
        { label: p.peakDelay, value: num(m.mean_peak_delay_min), threshold: num(m.threshold_max_peak_delay_min), unit: min, direction: "max", digits: 1 },
        { label: u.gpsAge, value: num(m.gps_age_hours), threshold: state.thresholds.max_gps_age_hours, unit: h, direction: "max", digits: 1 },
      ];
    case "complaint_surge":
      return [
        { label: u.routeComplaints, value: num(m.complaints_30d_total), threshold: num(m.threshold_min_route_complaints_30d), unit: "", direction: "min", digits: 0, trigger: true },
      ];
    case "insufficient_evidence":
      return [
        { label: u.gpsAge, value: num(m.gps_age_hours), threshold: num(m.max_gps_age_hours), unit: h, direction: "max", digits: 0 },
        { label: u.gpsCoverage, value: num(m.gps_coverage_pct), threshold: num(m.min_gps_coverage_pct), unit: pct, direction: "min", digits: 0 },
      ];
    default:
      return [
        { label: u.edgeComplaints, value: num(m.complaints_30d), threshold: num(m.threshold_min_edge_complaints_30d), unit: "", direction: "min", digits: 0, trigger: true },
        { label: u.distanceToStop, value: num(m.nearest_stop_distance_m), threshold: num(m.catchment_walk_radius_m), unit: meters, direction: "max", digits: 0 },
      ];
  }
}

export function flagHeadline(flag: RouteFlag): string {
  const metric = flagMetrics(flag)[0];
  if (!metric || metric.value === null) return "—";
  const v = metric.digits === 0 ? Math.round(metric.value) : Number(metric.value.toFixed(metric.digits));
  return `${v}${metric.unit}`;
}

function fail(err: unknown, title?: string) {
  toaster.push(errorText(err), "error", title);
}

async function guarded<T>(fn: () => Promise<T>, title?: string): Promise<T | undefined> {
  try {
    return await fn();
  } catch (err) {
    fail(err, title);
    return undefined;
  }
}

export async function signInAs(role: Role) {
  state.authError = "";
  state.authBusy = true;
  try {
    const name = role === "mobility_planner" ? "Gent (Mobility Planner)" : "Staff Analyst (Read-Only)";
    const res = await client.mintDevToken(role, name);
    state.actor = { name: res.name, roles: res.roles };
    state.role = role;
    await loadAll();
  } catch (err) {
    state.authError = errorText(err);
  } finally {
    state.authBusy = false;
  }
}

export async function signInWithBearer(token: string): Promise<boolean> {
  state.authError = "";
  state.authBusy = true;
  try {
    const ctx = await client.authenticateWithBearer(token);
    state.actor = { name: ctx.name || ctx.sub, roles: ctx.roles };
    state.role = ctx.roles.includes("mobility_planner") ? "mobility_planner" : "mobility_analyst";
    await loadAll();
    return true;
  } catch (err) {
    state.authError = errorText(err);
    return false;
  } finally {
    state.authBusy = false;
  }
}

export async function loadAll() {
  await Promise.all([loadRoutes(), loadFlags(), loadFeedback(), loadSpatial(), loadDiff(), loadDocTitles()]);
}

async function loadDocTitles() {
  try {
    const res = await client.getJson<{ documents: Array<{ document_id: string; document_name: string }> }>("/api/documents");
    state.docTitles = Object.fromEntries(res.documents.map((d) => [d.document_id, d.document_name]));
  } catch {
    state.docTitles = {};
  }
}

let previewSeq = 0;
export async function previewFlagCount() {
  const seq = ++previewSeq;
  state.previewBusy = true;
  try {
    const res = await client.postJson<{ flags: RouteFlag[] }>(`${API}/flags/preview`, {
      snapshot_id: state.snapshotId,
      thresholds: { ...state.thresholds },
    });
    if (seq === previewSeq) state.previewCount = res.flags.length;
  } catch {
    if (seq === previewSeq) state.previewCount = null;
  } finally {
    if (seq === previewSeq) state.previewBusy = false;
  }
}

export async function loadRoutes() {
  await guarded(async () => {
    const res = await client.getJson<{ available_snapshots: SnapshotMeta[]; routes: RouteSummary[] }>(
      `${API}/routes?snapshot=${encodeURIComponent(state.snapshotId)}`,
    );
    state.snapshots = res.available_snapshots;
    state.routes = res.routes;
    await loadProfile(state.selectedRouteId);
  });
}

let profileSeq = 0;
export async function loadProfile(routeId: string) {
  state.selectedRouteId = routeId;
  const seq = ++profileSeq;
  state.profileLoading = true;
  try {
    const profile = await client.getJson<RouteProfile>(
      `${API}/routes/${encodeURIComponent(routeId)}/profile?snapshot=${encodeURIComponent(state.snapshotId)}`,
    );
    if (seq === profileSeq) state.profile = profile;
  } catch (err) {
    if (seq === profileSeq) fail(err);
  } finally {
    if (seq === profileSeq) state.profileLoading = false;
  }
}

let spatialSeq = 0;
export async function loadSpatial() {
  const seq = ++spatialSeq;
  try {
    const data = await client.getJson<SpatialCorridors>(
      `${API}/spatial/corridors?snapshot=${encodeURIComponent(state.snapshotId)}&catchment_m=${encodeURIComponent(String(state.catchmentM))}`,
    );
    if (seq === spatialSeq) state.spatial = data;
  } catch (err) {
    if (seq === spatialSeq) fail(err);
  }
}

export async function loadDiff() {
  try {
    state.diff = await client.getJson<SnapshotDiff>(
      `${API}/snapshots/diff?from_snapshot=${BASELINE_SNAPSHOT}&to_snapshot=${CURRENT_SNAPSHOT}`,
    );
  } catch {
    state.diff = null;
  }
}

function syncDrafts(items: RouteFlag[]) {
  for (const item of items) {
    if (!state.drafts[item.flag_id]) {
      state.drafts[item.flag_id] = {
        status: item.disposition?.status ?? "scheduled_for_review",
        note: "",
        busy: false,
        error: "",
      };
    }
  }
  if (!items.some((f) => f.flag_id === state.selectedFlagId)) {
    state.selectedFlagId = items[0]?.flag_id ?? null;
  }
}

export async function loadFlags() {
  state.flagsLoading = true;
  try {
    const res = await client.getJson<{ flags: RouteFlag[]; persisted?: boolean }>(
      `${API}/flags?snapshot_id=${encodeURIComponent(state.snapshotId)}`,
    );
    state.flags = res.flags;
    state.flagsPersisted = true;
    syncDrafts(res.flags);
  } catch (err) {
    fail(err);
  } finally {
    state.flagsLoading = false;
  }
}

export async function evaluateFlags() {
  state.evaluating = true;
  try {
    const endpoint = isPlanner.value ? `${API}/flags/evaluate` : `${API}/flags/preview`;
    const res = await client.postJson<{ flags: RouteFlag[]; persisted?: boolean }>(endpoint, {
      snapshot_id: state.snapshotId,
      thresholds: { ...state.thresholds },
    });
    state.flags = res.flags;
    state.flagsPersisted = isPlanner.value && res.persisted !== false;
    for (const f of res.flags) {
      if (f.revision_id) state.selectedRevision[f.flag_id] = f.revision_id;
      delete state.revisions[f.flag_id];
    }
    syncDrafts(res.flags);
    toaster.push(`${res.flags.length} ${ui.value.flagCount} · ${state.flagsPersisted ? ui.value.persisted : ui.value.previewOnly}`, "ok");
  } catch (err) {
    fail(err);
  } finally {
    state.evaluating = false;
  }
}

export async function loadRevisions(flagId: string) {
  await guarded(async () => {
    const res = await client.getJson<{ revisions: FlagRevision[] }>(`${API}/flags/${encodeURIComponent(flagId)}/revisions`);
    state.revisions[flagId] = res.revisions;
    if (!state.selectedRevision[flagId] && res.revisions.length > 0) {
      state.selectedRevision[flagId] = res.revisions[res.revisions.length - 1]!.revision_id;
    }
  });
}

export async function submitDisposition(flagId: string) {
  const draft = state.drafts[flagId];
  if (!draft) return;
  if (!draft.note.trim()) {
    draft.error = t.value.flags.noteRequired;
    return;
  }
  draft.error = "";
  draft.busy = true;
  try {
    const target = state.flags.find((f) => f.flag_id === flagId);
    const res = await client.postJson<{
      current_disposition: DispositionRecord;
      audit_history: DispositionRecord[];
      audit_entries_total: number;
    }>(`${API}/flags/${encodeURIComponent(flagId)}/disposition`, {
      status: draft.status,
      note: draft.note.trim(),
      expected_revision_id: target?.revision_id,
    });
    if (target) {
      target.disposition = res.current_disposition;
      target.disposition_history = res.audit_history;
    }
    draft.note = "";
    toaster.push(
      `${t.value.flags.statuses[res.current_disposition.status] ?? res.current_disposition.status} · audit #${res.audit_entries_total}`,
      "ok",
      ui.value.recorded,
    );
  } catch (err) {
    draft.error = errorText(err);
  } finally {
    draft.busy = false;
  }
}

export async function downloadFlagBrief(flagId: string, format: "md" | "pdf") {
  const revId = state.selectedRevision[flagId];
  const revParam = revId ? `&revision_id=${encodeURIComponent(revId)}` : "";
  await guarded(async () => {
    await client.download(
      `${API}/flags/${encodeURIComponent(flagId)}/brief?format=${format}&lang=${encodeURIComponent(state.locale)}${revParam}`,
      `${flagId}-${revId ? `${revId}-` : ""}${state.locale}-brief.${format}`,
    );
    toaster.push(`${format.toUpperCase()} · ${flagId}`, "info", ui.value.downloadStarted);
  });
}

export async function downloadRoutePacket(format: "md" | "pdf") {
  const routeId = state.selectedRouteId;
  await guarded(async () => {
    await client.download(
      `${API}/routes/${encodeURIComponent(routeId)}/brief?format=${format}&lang=${encodeURIComponent(state.locale)}&snapshot=${encodeURIComponent(state.snapshotId)}`,
      `pristina-line-${routeId}-${state.locale}-committee-packet.${format}`,
    );
    toaster.push(`${t.value.profiles.linePrefix} ${routeId} · ${format.toUpperCase()}`, "info", ui.value.downloadStarted);
  });
}

export async function openEvidence(docId: string) {
  Object.assign(state.evidence, { open: true, docId, name: docTitle(docId), loading: true, chunks: [], error: "" });
  try {
    const res = await client.getJson<{ document_id: string; chunks: EvidenceChunk[] }>(
      `${API}/documents/${encodeURIComponent(docId)}/chunks`,
    );
    if (state.evidence.docId !== docId) return;
    state.evidence.chunks = res.chunks;
    if (!state.docTitles[docId] && res.chunks[0]) state.docTitles[docId] = res.chunks[0].document_name;
    state.evidence.name = docTitle(docId);
  } catch (err) {
    if (state.evidence.docId === docId) state.evidence.error = errorText(err);
  } finally {
    if (state.evidence.docId === docId) state.evidence.loading = false;
  }
}

export async function loadFeedback() {
  await guarded(async () => {
    state.feedback = await client.getJson<FeedbackDashboard>(`${API}/feedback/dashboard`);
  });
}

export function focusFlagFor(locationType: "route" | "neighborhood", locationId: string) {
  const match = state.flags.find((f) => f.location_type === locationType && f.location_id === locationId);
  if (!match) return false;
  state.selectedFlagId = match.flag_id;
  state.view = "flags";
  return true;
}

let catchmentTimer: ReturnType<typeof setTimeout> | undefined;
let previewTimer: ReturnType<typeof setTimeout> | undefined;

export function initStore() {
  watch(
    () => state.locale,
    (val) => {
      document.documentElement.lang = val;
      document.title = ui.value.docTitle;
      try {
        localStorage.setItem(LOCALE_KEY, val);
      } catch {
        // Persisting the choice is a convenience only.
      }
    },
    { immediate: true },
  );
  watch(
    () => [state.snapshotId, ...Object.values(state.thresholds)],
    () => {
      if (!state.actor) return;
      clearTimeout(previewTimer);
      previewTimer = setTimeout(() => void previewFlagCount(), 260);
    },
  );
  watch(
    () => state.snapshotId,
    () => {
      if (!state.actor) return;
      void loadRoutes();
      void loadFlags();
      void loadSpatial();
    },
  );
  watch(
    () => state.catchmentM,
    () => {
      if (!state.actor) return;
      clearTimeout(catchmentTimer);
      catchmentTimer = setTimeout(() => void loadSpatial(), 220);
    },
  );
  void signInAs("mobility_planner");
}
