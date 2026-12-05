<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GenieBffClient, GenieChatPanel } from "@genai-cities/genie-ui";
import { computed, onMounted, reactive, ref, watch } from "vue";
import { LOCALES, type PristinaLocale } from "./locales.ts";

interface SnapshotMeta {
  snapshot_id: string;
  captured_at: string;
  period_label: string;
}

interface RouteSummary {
  route_id: string;
  route_name_sq: string;
  route_name_sr_latn: string;
  route_name_sr_cyrl: string;
  route_name_en: string;
  corridor_summary: string;
  scheduled_headway_min: number;
  observed_headway_min: number | null;
  headway_variance_pct: number | null;
  mean_peak_delay_min: number | null;
  gps_age_hours: number | null;
  gps_coverage_pct: number;
  data_status: "sufficient" | "insufficient_evidence";
  complaints_30d_total: number | string;
}

interface BusStopItem {
  stop_id: string;
  name_sq: string;
  name_sr_latn: string;
  name_sr_cyrl: string;
  name_en: string;
  lon: number;
  lat: number;
  inside_pristina_jurisdiction: boolean;
}

interface RouteProfile extends RouteSummary {
  snapshot_id: string;
  gps_last_seen_at: string | null;
  complaints_by_neighborhood: Record<string, number | string>;
  stops: BusStopItem[];
  evidence_doc_ids: string[];
  jurisdiction_note: string | null;
  underreporting_caveat: string;
}

interface FlagRevisionItem {
  revision_id: string;
  snapshot_id: string;
  evaluated_at: string;
}

interface DispositionRecord {
  audit_id: number;
  flag_id: string;
  revision_id?: string;
  status: string;
  note: string;
  actor_sub: string;
  actor_name: string;
  recorded_at: string;
}

interface RouteFlagItem {
  flag_id: string;
  revision_id?: string;
  flag_type: string;
  location_type: "route" | "neighborhood";
  location_id: string;
  location_label: string;
  snapshot_id: string;
  threshold_profile_version: string;
  threshold_profile_status: string;
  engine_version: string;
  triggered_rule: string;
  metrics: Record<string, unknown>;
  evidence_doc_ids: string[];
  underreporting_caveat: string;
  disposition: DispositionRecord | null;
  disposition_history?: DispositionRecord[];
}

interface SpatialCorridorsData {
  snapshot_id: string;
  catchment_walk_radius_m: number;
  borders_drawn: boolean;
  routes: Array<{
    route_id: string;
    label: string;
    data_status: string;
    headway_variance_pct: number | null;
    stops: BusStopItem[];
  }>;
  neighborhoods: Array<{
    neighborhood_id: string;
    name_sq: string;
    name_sr_latn: string;
    name_sr_cyrl: string;
    lon: number;
    lat: number;
    nearest_stop_distance_m: number;
    outside_catchment: boolean;
    complaints_30d_display: string;
    growth_note: string;
  }>;
}

interface SnapshotDiffData {
  from_snapshot_id: string;
  to_snapshot_id: string;
  route_deltas: Array<{
    route_id: string;
    from_data_status: string;
    to_data_status: string;
    delta_headway_variance_pct: number | null;
    delta_peak_delay_min: number | null;
    delta_complaints_30d: number | null;
  }>;
  newly_triggered_flags: Array<{ location_type: string; location_id: string; flag_type: string }>;
  resolved_flags: Array<{ location_type: string; location_id: string; flag_type: string }>;
}

interface EvidenceChunkItem {
  document_id: string;
  document_name: string;
  locator: string;
  original_language: string;
  snippet: string;
  original_excerpt?: string;
}

interface FeedbackCell {
  neighborhood_id: string;
  neighborhood_label: string;
  theme_id: string;
  theme_label_en: string;
  theme_label_sq: string;
  theme_label_sr: string;
  count: number | null;
  suppressed: boolean;
  display_value: string;
}

interface FeedbackDashboardData {
  suppression_k: number;
  suppressed_cell_count: number;
  underreporting_caveat: string;
  cells: FeedbackCell[];
  social_media_sentiment: {
    data_origin: string;
    requires_dpia: boolean;
    caveat: string;
    items: Array<{
      corridor_or_area: string;
      topic: string;
      mention_band: string;
      tone_summary: string;
    }>;
  };
}

const client = new GenieBffClient("");

const locale = ref<PristinaLocale>("en");
const t = computed(() => LOCALES[locale.value]);
const activeTab = ref<"chat" | "flags" | "profiles" | "feedback">("chat");

const activeRole = ref<"mobility_planner" | "mobility_analyst">("mobility_planner");
const signedInActor = ref<{ name: string; roles: string[] } | null>(null);
const authError = ref("");

// Optional cross-department permitting scope toggle (explicitly OFF by default per MVP boundary).
const includePermitting = ref(false);
const activeChatCategories = computed(() => (includePermitting.value ? ["transit", "permitting"] : ["transit"]));

// Snapshot & Routes state.
const snapshots = ref<SnapshotMeta[]>([]);
const selectedSnapshot = ref("2026-11-w4");
const routes = ref<RouteSummary[]>([]);
const selectedRouteId = ref("3");
const routeProfile = ref<RouteProfile | null>(null);

// Deterministic Flagging Engine state.
const thresholds = reactive({
  threshold_profile_version: "placeholder-v1.0",
  threshold_profile_status: "placeholder_not_municipal_policy" as const,
  max_headway_variance_pct: 25,
  max_peak_delay_min: 8,
  min_route_complaints_30d: 15,
  max_gps_age_hours: 72,
  min_gps_coverage_pct: 50,
  catchment_walk_radius_m: 500,
  min_edge_complaints_30d: 12,
});
const flags = ref<RouteFlagItem[]>([]);
const flagsBusy = ref(false);
const flagsPreviewOnly = ref(false);
const flagError = ref("");
const bearerTokenInput = ref("");
const dispositionDrafts = reactive<Record<string, { status: string; note: string }>>({});
const dispositionFeedback = reactive<Record<string, string>>({});
const flagRevisions = reactive<Record<string, FlagRevisionItem[]>>({});
const selectedFlagRevision = reactive<Record<string, string>>({});

// Optional Resident Feedback Dashboard + Spatial Corridor Map + Evidence Drawer state.
const feedbackData = ref<FeedbackDashboardData | null>(null);
const spatialData = ref<SpatialCorridorsData | null>(null);
const snapshotDiff = ref<SnapshotDiffData | null>(null);
const mapCatchmentM = ref(500);
const inspectingEvidence = ref<{ document_id: string; chunks: EvidenceChunkItem[] } | null>(null);
const mapRouteColors: Record<string, string> = {
  "1": "#38bdf8",
  "1A": "#60a5fa",
  "3": "#f43f5e",
  "3B": "#fb923c",
  "3C": "#a78bfa",
  "4": "#94a3b8",
  "7C": "#2dd4bf",
};

const kpiStats = computed(() => ({
  routes: routes.value.length,
  flags: flags.value.length,
  staleGps: routes.value.filter((r) => r.data_status === "insufficient_evidence").length,
  edgeGaps: spatialData.value?.neighborhoods.filter((n) => n.outside_catchment).length ?? 0,
}));

function projectPristinaSvg(lon: number, lat: number): { x: number; y: number } {
  const minLon = 21.125;
  const maxLon = 21.215;
  const minLat = 42.615;
  const maxLat = 42.685;
  const x = 34 + ((lon - minLon) / (maxLon - minLon)) * 652;
  const y = 306 - ((lat - minLat) / (maxLat - minLat)) * 276;
  return { x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10 };
}

function polylinePoints(stops: BusStopItem[]): string {
  return stops
    .map((st) => {
      const p = projectPristinaSvg(st.lon, st.lat);
      return `${p.x},${p.y}`;
    })
    .join(" ");
}

function catchmentRadiusPx(): number {
  // ~7.4 km longitude span across 652 px => ~0.088 px/m.
  return Math.max(8, Math.round(mapCatchmentM.value * 0.088));
}

async function signInAs(role: "mobility_planner" | "mobility_analyst") {
  authError.value = "";
  try {
    const name = role === "mobility_planner" ? "Gent (Mobility Planner)" : "Staff Analyst (Read-Only)";
    const res = await client.mintDevToken(role, name);
    signedInActor.value = { name: res.name, roles: res.roles };
    activeRole.value = role;
    await loadAllDomainData();
  } catch (err) {
    authError.value = err instanceof Error ? err.message : String(err);
  }
}

async function signInWithOidcBearer() {
  authError.value = "";
  try {
    const ctx = await client.authenticateWithBearer(bearerTokenInput.value);
    signedInActor.value = { name: ctx.name || ctx.sub, roles: ctx.roles };
    activeRole.value = ctx.roles.includes("mobility_planner") ? "mobility_planner" : "mobility_analyst";
    bearerTokenInput.value = "";
    await loadAllDomainData();
  } catch (err) {
    authError.value = err instanceof Error ? err.message : String(err);
  }
}

async function loadRoutesAndProfile() {
  const res = await client.getJson<{
    active_snapshot: SnapshotMeta;
    available_snapshots: SnapshotMeta[];
    routes: RouteSummary[];
  }>(`/api/domain/pristina/routes?snapshot=${encodeURIComponent(selectedSnapshot.value)}`);
  snapshots.value = res.available_snapshots;
  routes.value = res.routes;
  await loadRouteProfile(selectedRouteId.value);
}

async function loadRouteProfile(routeId: string) {
  selectedRouteId.value = routeId;
  routeProfile.value = await client.getJson<RouteProfile>(
    `/api/domain/pristina/routes/${encodeURIComponent(routeId)}/profile?snapshot=${encodeURIComponent(selectedSnapshot.value)}`,
  );
}

async function loadFlags() {
  const res = await client.getJson<{ flags: RouteFlagItem[] }>(
    `/api/domain/pristina/flags?snapshot_id=${encodeURIComponent(selectedSnapshot.value)}`,
  );
  flags.value = res.flags;
  syncDrafts(res.flags);
}

async function evaluateFlags() {
  flagsBusy.value = true;
  flagError.value = "";
  try {
    const isPlanner = Boolean(signedInActor.value?.roles.includes("mobility_planner"));
    const endpoint = isPlanner ? "/api/domain/pristina/flags/evaluate" : "/api/domain/pristina/flags/preview";
    const res = await client.postJson<{ flags: RouteFlagItem[]; persisted?: boolean }>(endpoint, {
      snapshot_id: selectedSnapshot.value,
      thresholds: { ...thresholds },
    });
    flags.value = res.flags;
    flagsPreviewOnly.value = !isPlanner || res.persisted === false;
    for (const f of res.flags) {
      if (f.revision_id) {
        selectedFlagRevision[f.flag_id] = f.revision_id;
      }
      delete flagRevisions[f.flag_id];
    }
    syncDrafts(res.flags);
  } catch (err) {
    flagError.value = err instanceof Error ? err.message : String(err);
  } finally {
    flagsBusy.value = false;
  }
}

function syncDrafts(items: RouteFlagItem[]) {
  for (const item of items) {
    if (!dispositionDrafts[item.flag_id]) {
      dispositionDrafts[item.flag_id] = {
        status: item.disposition?.status ?? "scheduled_for_review",
        note: "",
      };
    }
  }
}

async function loadFlagRevisions(flagId: string) {
  flagError.value = "";
  try {
    const res = await client.getJson<{ revisions: FlagRevisionItem[] }>(
      `/api/domain/pristina/flags/${encodeURIComponent(flagId)}/revisions`,
    );
    flagRevisions[flagId] = res.revisions;
    if (!selectedFlagRevision[flagId] && res.revisions.length > 0) {
      selectedFlagRevision[flagId] = res.revisions[res.revisions.length - 1]!.revision_id;
    }
  } catch (err) {
    flagError.value = err instanceof Error ? err.message : String(err);
  }
}

async function submitDisposition(flagId: string) {
  const draft = dispositionDrafts[flagId];
  if (!draft || !draft.note.trim()) {
    dispositionFeedback[flagId] = t.value.flags.noteRequired;
    return;
  }
  dispositionFeedback[flagId] = "";
  try {
    const target = flags.value.find((f) => f.flag_id === flagId);
    const res = await client.postJson<{
      current_disposition: DispositionRecord;
      audit_history: DispositionRecord[];
      audit_entries_total: number;
    }>(`/api/domain/pristina/flags/${encodeURIComponent(flagId)}/disposition`, {
      status: draft.status,
      note: draft.note.trim(),
      expected_revision_id: target?.revision_id,
    });
    if (target) {
      target.disposition = res.current_disposition;
      target.disposition_history = res.audit_history;
    }
    draft.note = "";
    dispositionFeedback[flagId] = `Recorded (${res.current_disposition.status}, audit #${res.audit_entries_total}).`;
  } catch (err) {
    dispositionFeedback[flagId] = err instanceof Error ? err.message : String(err);
  }
}

async function downloadBrief(flagId: string, format: "md" | "pdf") {
  flagError.value = "";
  try {
    const revId = selectedFlagRevision[flagId];
    const revParam = revId ? `&revision_id=${encodeURIComponent(revId)}` : "";
    const resp = await fetch(
      `/api/domain/pristina/flags/${encodeURIComponent(flagId)}/brief?format=${format}&lang=${encodeURIComponent(locale.value)}${revParam}`,
      { headers: client.headers() },
    );
    if (!resp.ok) {
      throw new Error(`Brief export failed (HTTP ${resp.status}): ${await resp.text()}`);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${flagId}-${revId ? `${revId}-` : ""}${locale.value}-brief.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (err) {
    flagError.value = err instanceof Error ? err.message : String(err);
  }
}

async function downloadRoutePacket(routeId: string, format: "md" | "pdf") {
  flagError.value = "";
  try {
    const resp = await fetch(
      `/api/domain/pristina/routes/${encodeURIComponent(routeId)}/brief?format=${format}&lang=${encodeURIComponent(locale.value)}&snapshot=${encodeURIComponent(selectedSnapshot.value)}`,
      { headers: client.headers() },
    );
    if (!resp.ok) {
      throw new Error(`Packet export failed (HTTP ${resp.status}): ${await resp.text()}`);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `pristina-line-${routeId}-${locale.value}-committee-packet.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (err) {
    flagError.value = err instanceof Error ? err.message : String(err);
  }
}

async function inspectEvidenceDoc(docId: string) {
  flagError.value = "";
  try {
    inspectingEvidence.value = await client.getJson<{ document_id: string; chunks: EvidenceChunkItem[] }>(
      `/api/domain/pristina/documents/${encodeURIComponent(docId)}/chunks`,
    );
  } catch (err) {
    flagError.value = err instanceof Error ? err.message : String(err);
  }
}

async function loadSpatialCorridors() {
  spatialData.value = await client.getJson<SpatialCorridorsData>(
    `/api/domain/pristina/spatial/corridors?snapshot=${encodeURIComponent(selectedSnapshot.value)}&catchment_m=${encodeURIComponent(String(mapCatchmentM.value))}`,
  );
}

async function loadSnapshotDiff() {
  try {
    snapshotDiff.value = await client.getJson<SnapshotDiffData>(
      "/api/domain/pristina/snapshots/diff?from_snapshot=2026-10-w4&to_snapshot=2026-11-w4",
    );
  } catch {
    snapshotDiff.value = null;
  }
}

async function loadFeedbackDashboard() {
  feedbackData.value = await client.getJson<FeedbackDashboardData>("/api/domain/pristina/feedback/dashboard");
}

async function loadAllDomainData() {
  await Promise.all([
    loadRoutesAndProfile(),
    loadFlags(),
    loadFeedbackDashboard(),
    loadSpatialCorridors(),
    loadSnapshotDiff(),
  ]);
}

function localizedRouteName(r: RouteSummary): string {
  if (locale.value === "sq") return r.route_name_sq;
  if (locale.value === "sr") return `${r.route_name_sr_cyrl} (${r.route_name_sr_latn})`;
  return r.route_name_en;
}

function localizedStopName(st: BusStopItem): string {
  if (locale.value === "sq") return st.name_sq;
  if (locale.value === "sr") return `${st.name_sr_cyrl} (${st.name_sr_latn})`;
  return st.name_en;
}

function localizedNeighborhoodMapName(nbh: { name_sq: string; name_sr_latn: string; name_sr_cyrl: string }): string {
  if (locale.value === "sr") return nbh.name_sr_cyrl.split(" — ")[0] ?? nbh.name_sr_cyrl;
  return nbh.name_sq.split(" — ")[0] ?? nbh.name_sq;
}

function localizedTheme(cell: FeedbackCell): string {
  if (locale.value === "sq") return cell.theme_label_sq;
  if (locale.value === "sr") return cell.theme_label_sr;
  return cell.theme_label_en;
}

function flagBadgeClass(flagType: string): string {
  if (flagType === "insufficient_evidence") return "genie-badge-danger";
  if (flagType === "demand_mismatch" || flagType === "coverage_concern_demand_unknown") return "genie-badge-abstained";
  return "genie-badge-grounded";
}

watch(selectedSnapshot, () => {
  if (signedInActor.value) {
    void loadRoutesAndProfile();
    void loadFlags();
    void loadSpatialCorridors();
  }
});

watch(mapCatchmentM, () => {
  if (signedInActor.value) {
    void loadSpatialCorridors();
  }
});

watch(locale, (val) => {
  document.documentElement.lang = val;
}, { immediate: true });

onMounted(() => {
  void signInAs("mobility_planner");
});
</script>

<template>
  <div class="genie-shell theme-pristina">
    <header class="genie-header">
      <div>
        <div class="top-badges">
          <span class="genie-badge genie-badge-grounded"><span class="live-dot" aria-hidden="true" /> {{ t.staffBadge }}</span>
          <span class="genie-badge genie-badge-abstained">BUILT_SYNTHETIC</span>
        </div>
        <h1>{{ t.title }}</h1>
        <p class="genie-subtitle">{{ t.subtitle }}</p>
      </div>

      <div class="header-controls">
        <div class="ctrl-group">
          <span>{{ t.languageLabel }}</span>
          <div class="lang-pills" role="group" aria-label="Language selector">
            <button type="button" class="lang-pill-btn" :class="{ active: locale === 'en' }" :aria-pressed="locale === 'en'" @click="locale = 'en'">EN</button>
            <button type="button" class="lang-pill-btn" :class="{ active: locale === 'sq' }" :aria-pressed="locale === 'sq'" @click="locale = 'sq'">SQ</button>
            <button type="button" class="lang-pill-btn" :class="{ active: locale === 'sr' }" :aria-pressed="locale === 'sr'" @click="locale = 'sr'">SR</button>
          </div>
        </div>

        <label class="ctrl-group">
          <span>{{ t.roleLabel }}</span>
          <select
            :value="activeRole"
            aria-label="Staff role selector"
            @change="signInAs(($event.target as HTMLSelectElement).value as 'mobility_planner' | 'mobility_analyst')"
          >
            <option value="mobility_planner">{{ t.plannerRole }}</option>
            <option value="mobility_analyst">{{ t.analystRole }}</option>
          </select>
        </label>
      </div>
    </header>

    <div class="genie-banner" role="status">
      <svg width="18" height="18" viewBox="0 0 20 20" fill="none" style="flex: 0 0 auto; margin-top: 2px" aria-hidden="true">
        <path d="M10 2L3 5v5c0 4.2 3 7.8 7 9 4-1.2 7-4.8 7-9V5l-7-3z" stroke="#d97706" stroke-width="1.6" stroke-linejoin="round" />
        <path d="M10 7v4m0 2.5h.01" stroke="#b45309" stroke-width="1.8" stroke-linecap="round" />
      </svg>
      <strong>{{ t.preparatoryBanner }}</strong>
    </div>

    <section v-if="signedInActor" class="kpi-strip" aria-label="Transit network summary">
      <div class="kpi-tile" style="--kpi-accent: #0284c7">
        <span class="kpi-tile-label">Monitored Corridors</span>
        <span class="kpi-tile-val">{{ kpiStats.routes }}</span>
        <span class="kpi-tile-sub">Snapshot {{ selectedSnapshot }}</span>
      </div>
      <div class="kpi-tile" style="--kpi-accent: #6d28d9">
        <span class="kpi-tile-label">Active Review Flags</span>
        <span class="kpi-tile-val">{{ kpiStats.flags }}</span>
        <span class="kpi-tile-sub">Deterministic rule engine</span>
      </div>
      <div class="kpi-tile" style="--kpi-accent: #dc2626">
        <span class="kpi-tile-label">Stale GPS Abstentions</span>
        <span class="kpi-tile-val">{{ kpiStats.staleGps }}</span>
        <span class="kpi-tile-sub">Insufficient evidence guardrail</span>
      </div>
      <div class="kpi-tile" style="--kpi-accent: #d97706">
        <span class="kpi-tile-label">Edge Gaps &gt; {{ mapCatchmentM }}m</span>
        <span class="kpi-tile-val">{{ kpiStats.edgeGaps }}</span>
        <span class="kpi-tile-sub">Outside walk catchment</span>
      </div>
    </section>

    <p v-if="authError" class="genie-badge genie-badge-danger" role="alert">{{ authError }}</p>

    <section v-if="!signedInActor" class="genie-card">
      <p>{{ t.signInPrompt }}</p>
      <div style="display: flex; flex-wrap: wrap; gap: 0.65rem; align-items: center; margin-top: 0.65rem">
        <button type="button" class="genie-btn" @click="signInAs('mobility_planner')">
          {{ t.signInAction }}
        </button>
        <input
          v-model="bearerTokenInput"
          type="password"
          :placeholder="t.oidcPlaceholder"
          :aria-label="t.oidcPlaceholder"
          class="oidc-input"
        />
        <button type="button" class="genie-btn-secondary" @click="signInWithOidcBearer">
          {{ t.oidcSignInAction }}
        </button>
      </div>
    </section>

    <main v-else>
      <nav class="tab-bar" role="tablist" aria-label="Pristina Planner Views">
        <button
          type="button"
          role="tab"
          :aria-selected="activeTab === 'chat'"
          class="tab-btn"
          :class="{ active: activeTab === 'chat' }"
          @click="activeTab = 'chat'"
        >
          1. {{ t.tabs.chat }}
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="activeTab === 'flags'"
          class="tab-btn"
          :class="{ active: activeTab === 'flags' }"
          @click="activeTab = 'flags'"
        >
          2. {{ t.tabs.flags }} ({{ flags.length }})
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="activeTab === 'profiles'"
          class="tab-btn"
          :class="{ active: activeTab === 'profiles' }"
          @click="activeTab = 'profiles'"
        >
          3. {{ t.tabs.profiles }}
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="activeTab === 'feedback'"
          class="tab-btn"
          :class="{ active: activeTab === 'feedback' }"
          @click="activeTab = 'feedback'"
        >
          4. {{ t.tabs.feedback }}
        </button>
      </nav>

      <!-- Tab 1: Evidence Chat (MVP) -->
      <section v-show="activeTab === 'chat'" class="tab-panel">
        <div class="genie-card scope-card">
          <label class="toggle-row">
            <input v-model="includePermitting" type="checkbox" />
            <span>
              <strong>{{ t.chat.permittingToggle }}</strong>
              <span class="muted-line">{{ t.chat.permittingHint }}</span>
            </span>
          </label>
          <span class="genie-badge" :class="includePermitting ? 'genie-badge-abstained' : 'genie-badge-grounded'">
            {{ includePermitting ? t.chat.scopeWithPermitting : t.chat.scopeTransitOnly }}
          </span>
        </div>

        <GenieChatPanel
          :client="client"
          :language="locale"
          :placeholder="t.chat.placeholder"
          :category-labels="activeChatCategories"
          :suggested-prompts="t.chat.suggestedPrompts"
          :footer-note="t.footnote"
          :labels="t.chatLabels"
        />
      </section>

      <!-- Tab 2: Deterministic Route Review Flags & Human Dispositions (MVP) -->
      <section v-show="activeTab === 'flags'" class="tab-panel">
        <div class="genie-card">
          <div class="panel-head">
            <h2>{{ t.flags.heading }}</h2>
            <label class="inline-select">
              <span>{{ t.flags.snapshotLabel }}:</span>
              <select v-model="selectedSnapshot">
                <option v-for="snap in snapshots" :key="snap.snapshot_id" :value="snap.snapshot_id">
                  {{ snap.snapshot_id }} — {{ snap.period_label }}
                </option>
              </select>
            </label>
          </div>

          <p class="placeholder-note">{{ t.flags.placeholderWarning }}</p>
          <p v-if="flagsPreviewOnly" class="genie-badge genie-badge-abstained" role="status">
            {{ t.flags.previewBanner }}
          </p>

          <form class="threshold-grid" @submit.prevent="evaluateFlags">
            <label>
              <span>{{ t.flags.maxHeadwayVar }}</span>
              <input v-model.number="thresholds.max_headway_variance_pct" type="number" min="1" max="200" step="1" />
            </label>
            <label>
              <span>{{ t.flags.maxPeakDelay }}</span>
              <input v-model.number="thresholds.max_peak_delay_min" type="number" min="1" max="120" step="0.5" />
            </label>
            <label>
              <span>{{ t.flags.minRouteComplaints }}</span>
              <input v-model.number="thresholds.min_route_complaints_30d" type="number" min="1" max="500" step="1" />
            </label>
            <label>
              <span>{{ t.flags.maxGpsAge }}</span>
              <input v-model.number="thresholds.max_gps_age_hours" type="number" min="1" max="720" step="1" />
            </label>
            <label>
              <span>{{ t.flags.walkCatchment }}</span>
              <input v-model.number="thresholds.catchment_walk_radius_m" type="number" min="100" max="3000" step="50" />
            </label>
            <label>
              <span>{{ t.flags.minEdgeComplaints }}</span>
              <input v-model.number="thresholds.min_edge_complaints_30d" type="number" min="1" max="500" step="1" />
            </label>
            <div class="threshold-submit">
              <button type="submit" class="genie-btn" :disabled="flagsBusy">
                {{ flagsBusy ? t.flags.evaluating : t.flags.evaluateBtn }}
              </button>
            </div>
          </form>

          <p v-if="flagError" class="genie-badge genie-badge-danger" role="alert">{{ flagError }}</p>
        </div>

        <div class="flag-list">
          <article v-for="flag in flags" :key="flag.flag_id" class="genie-card flag-card">
            <div class="flag-head">
              <div>
                <span class="genie-badge" :class="flagBadgeClass(flag.flag_type)">
                  {{ t.flags.flagTypes[flag.flag_type] ?? flag.flag_type }}
                </span>
                <span class="genie-badge genie-badge-abstained">{{ t.flags.preparatoryFlagBadge }}</span>
                <span class="meta-code">{{ flag.flag_id }}</span>
                <span v-if="flag.revision_id" class="meta-code">{{ flag.revision_id }}</span>
                <h3>{{ flag.location_label }}</h3>
              </div>
              <div class="brief-actions">
                <select
                  v-if="!flagsPreviewOnly && flagRevisions[flag.flag_id] && flagRevisions[flag.flag_id]!.length > 0"
                  v-model="selectedFlagRevision[flag.flag_id]"
                  class="rev-select"
                  :aria-label="t.flags.revisionLabel"
                >
                  <option
                    v-for="rev in flagRevisions[flag.flag_id]"
                    :key="rev.revision_id"
                    :value="rev.revision_id"
                  >
                    {{ rev.revision_id }} ({{ rev.evaluated_at.slice(0, 16) }}Z)
                  </option>
                </select>
                <button
                  type="button"
                  class="genie-chip"
                  :disabled="flagsPreviewOnly"
                  :title="flagsPreviewOnly ? t.flags.previewActionDisabledHint : undefined"
                  @click="loadFlagRevisions(flag.flag_id)"
                >
                  {{ t.flags.loadRevisions }}
                </button>
                <button
                  type="button"
                  class="genie-btn-secondary"
                  :disabled="flagsPreviewOnly"
                  :title="flagsPreviewOnly ? t.flags.previewActionDisabledHint : undefined"
                  @click="downloadBrief(flag.flag_id, 'md')"
                >
                  {{ t.flags.downloadMd }} ({{ locale }})
                </button>
                <button
                  type="button"
                  class="genie-btn"
                  :disabled="flagsPreviewOnly"
                  :title="flagsPreviewOnly ? t.flags.previewActionDisabledHint : undefined"
                  @click="downloadBrief(flag.flag_id, 'pdf')"
                >
                  {{ t.flags.downloadPdf }} ({{ locale }})
                </button>
              </div>
            </div>

            <p class="rule-text">{{ flag.triggered_rule }}</p>

            <div class="metrics-strip">
              <div v-for="(val, key) in flag.metrics" :key="key" class="metric-pill">
                <span class="metric-key">{{ key }}</span>
                <strong class="metric-val">{{ typeof val === "object" ? JSON.stringify(val) : String(val) }}</strong>
              </div>
            </div>

            <div v-if="flag.evidence_doc_ids.length" class="route-chips" style="margin: 8px 0">
              <button
                v-for="docId in flag.evidence_doc_ids"
                :key="docId"
                type="button"
                class="genie-chip"
                @click="inspectEvidenceDoc(docId)"
              >
                {{ t.flags.inspectSource }}: {{ docId }}
              </button>
            </div>

            <p class="caveat-line">{{ flag.underreporting_caveat }}</p>

            <div class="disposition-box">
              <h4>{{ t.flags.dispositionHeading }}</h4>
              <p v-if="flag.disposition" class="current-disp">
                <span class="genie-badge genie-badge-grounded">
                  {{ t.flags.statuses[flag.disposition.status] ?? flag.disposition.status }}
                </span>
                <span>{{ flag.disposition.actor_name }} ({{ flag.disposition.recorded_at.slice(0, 19) }}Z):</span>
                <em>{{ flag.disposition.note }}</em>
              </p>
              <p v-else class="muted-line">{{ t.flags.noDisposition }}</p>

              <ul v-if="flag.disposition_history && flag.disposition_history.length > 1" class="muted-line" style="margin: 6px 0; padding-left: 18px">
                <li v-for="hist in flag.disposition_history" :key="hist.audit_id">
                  <code>#{{ hist.audit_id }}</code> {{ hist.recorded_at.slice(0, 19) }}Z [{{ hist.status }}] {{ hist.actor_name }}: {{ hist.note }}
                </li>
              </ul>

              <p v-if="activeRole === 'mobility_analyst'" class="analyst-warn">
                {{ t.flags.analystReadOnlyNote }}
              </p>

              <form
                v-if="dispositionDrafts[flag.flag_id]"
                class="disp-form"
                @submit.prevent="submitDisposition(flag.flag_id)"
              >
                <select
                  v-model="dispositionDrafts[flag.flag_id]!.status"
                  :disabled="flagsPreviewOnly"
                  :aria-label="t.flags.statusLabel"
                >
                  <option value="acknowledged">{{ t.flags.statuses.acknowledged }}</option>
                  <option value="scheduled_for_review">{{ t.flags.statuses.scheduled_for_review }}</option>
                  <option value="needs_field_check">{{ t.flags.statuses.needs_field_check }}</option>
                  <option value="dismissed">{{ t.flags.statuses.dismissed }}</option>
                </select>
                <input
                  v-model="dispositionDrafts[flag.flag_id]!.note"
                  type="text"
                  :disabled="flagsPreviewOnly"
                  :placeholder="t.flags.notePlaceholder"
                  aria-label="Planner disposition rationale"
                />
                <button
                  type="submit"
                  class="genie-btn-secondary"
                  :disabled="flagsPreviewOnly"
                  :title="flagsPreviewOnly ? t.flags.previewActionDisabledHint : undefined"
                >
                  {{ t.flags.saveDisposition }}
                </button>
              </form>
              <p v-if="dispositionFeedback[flag.flag_id]" class="disp-feedback" role="status">
                {{ dispositionFeedback[flag.flag_id] }}
              </p>
            </div>
          </article>
        </div>

        <div v-if="inspectingEvidence" class="genie-card" role="region" :aria-label="t.flags.evidenceDrawerTitle" style="margin-top: 14px; border-left: 4px solid var(--genie-primary)">
          <div class="panel-head">
            <h3>{{ t.flags.evidenceDrawerTitle }}: {{ inspectingEvidence.document_id }} ({{ inspectingEvidence.chunks.length }} {{ t.flags.chunksLabel }})</h3>
            <button type="button" class="genie-btn-secondary" @click="inspectingEvidence = null">{{ t.close }}</button>
          </div>
          <div v-for="ch in inspectingEvidence.chunks" :key="ch.locator" style="margin-top: 8px; padding: 8px; background: var(--genie-surface-alt); border-radius: 6px">
            <div class="meta-code">{{ ch.document_name }} | {{ ch.locator }} | {{ ch.original_language }}</div>
            <p style="margin: 4px 0">{{ ch.snippet }}</p>
            <p v-if="ch.original_excerpt" class="muted-line" style="margin: 4px 0">{{ t.flags.originalLabel }}: {{ ch.original_excerpt }}</p>
          </div>
        </div>
      </section>

      <!-- Tab 3: Deterministic Route Profiles, Zero-Border Corridor Map & Monday Committee Packet -->
      <section v-show="activeTab === 'profiles'" class="tab-panel">
        <div v-if="spatialData" class="genie-card" style="margin-bottom: 14px">
          <div class="panel-head">
            <h2>{{ t.profiles.mapHeading }}</h2>
            <label class="inline-select">
              <span>{{ t.profiles.catchmentRadiusLabel }}: <strong>{{ mapCatchmentM }} m</strong></span>
              <input v-model.number="mapCatchmentM" type="range" min="200" max="1500" step="50" :aria-label="t.profiles.catchmentRadiusLabel" />
            </label>
          </div>
          <svg
            viewBox="0 0 720 340"
            class="corridor-svg"
            role="img"
            :aria-label="t.profiles.mapHeading"
          >
            <defs>
              <pattern id="pristinaGrid" width="36" height="36" patternUnits="userSpaceOnUse">
                <path d="M 36 0 L 0 0 0 36" fill="none" stroke="rgba(148,163,184,0.12)" stroke-width="0.8" />
              </pattern>
            </defs>
            <rect width="720" height="340" rx="12" fill="#0f172a" />
            <rect width="720" height="340" rx="12" fill="url(#pristinaGrid)" />
            <g v-for="r in spatialData.routes" :key="r.route_id">
              <polyline
                v-if="selectedRouteId === r.route_id"
                :points="polylinePoints(r.stops)"
                fill="none"
                :stroke="mapRouteColors[r.route_id] ?? '#38bdf8'"
                stroke-width="11"
                stroke-linecap="round"
                stroke-linejoin="round"
                opacity="0.22"
              />
              <polyline
                :points="polylinePoints(r.stops)"
                fill="none"
                :stroke="mapRouteColors[r.route_id] ?? '#38bdf8'"
                :stroke-width="selectedRouteId === r.route_id ? 4.4 : 2.2"
                stroke-linecap="round"
                stroke-linejoin="round"
                :stroke-dasharray="r.data_status === 'insufficient_evidence' ? '6 5' : undefined"
                :opacity="selectedRouteId === r.route_id ? 1 : 0.65"
                style="cursor: pointer; transition: opacity 0.2s ease, stroke-width 0.2s ease"
                @click="loadRouteProfile(r.route_id)"
              />
              <g v-for="st in r.stops" :key="`${r.route_id}-${st.stop_id}`">
                <circle
                  v-if="st.inside_pristina_jurisdiction"
                  :cx="projectPristinaSvg(st.lon, st.lat).x"
                  :cy="projectPristinaSvg(st.lon, st.lat).y"
                  :r="catchmentRadiusPx()"
                  fill="rgba(56, 189, 248, 0.06)"
                  stroke="rgba(56, 189, 248, 0.22)"
                  stroke-dasharray="3 3"
                />
                <circle
                  :cx="projectPristinaSvg(st.lon, st.lat).x"
                  :cy="projectPristinaSvg(st.lon, st.lat).y"
                  :r="selectedRouteId === r.route_id ? 5.2 : 3.6"
                  :fill="st.inside_pristina_jurisdiction ? (mapRouteColors[r.route_id] ?? '#38bdf8') : '#64748b'"
                  stroke="#0f172a"
                  stroke-width="1.5"
                  style="cursor: pointer"
                  @click="loadRouteProfile(r.route_id)"
                >
                  <title>{{ localizedStopName(st) }} ({{ t.profiles.linePrefix }} {{ r.route_id }})</title>
                </circle>
              </g>
            </g>
            <g v-for="nbh in spatialData.neighborhoods" :key="nbh.neighborhood_id">
              <rect
                :x="projectPristinaSvg(nbh.lon, nbh.lat).x - 6"
                :y="projectPristinaSvg(nbh.lon, nbh.lat).y - 6"
                width="12"
                height="12"
                rx="3"
                :fill="nbh.outside_catchment ? '#f59e0b' : '#10b981'"
                stroke="#0f172a"
                stroke-width="1.6"
              >
                <title>{{ localizedNeighborhoodMapName(nbh) }}: {{ nbh.nearest_stop_distance_m }} m</title>
              </rect>
              <text
                :x="projectPristinaSvg(nbh.lon, nbh.lat).x > 520 ? projectPristinaSvg(nbh.lon, nbh.lat).x - 10 : projectPristinaSvg(nbh.lon, nbh.lat).x + 10"
                :y="projectPristinaSvg(nbh.lon, nbh.lat).y + 4"
                :text-anchor="projectPristinaSvg(nbh.lon, nbh.lat).x > 520 ? 'end' : 'start'"
                font-size="10.5"
                :fill="nbh.outside_catchment ? '#fde68a' : '#e2e8f0'"
                font-weight="600"
              >
                {{ localizedNeighborhoodMapName(nbh) }} ({{ Math.round(nbh.nearest_stop_distance_m) }}m)
              </text>
            </g>
          </svg>
          <p class="muted-line" style="margin-top: 6px; font-size: 0.84rem">
            {{ t.profiles.mapLegendPrefix }} ({{ mapCatchmentM }} m). {{ t.profiles.mapLegendSuffix }} {{ t.footnote }}
          </p>
        </div>

        <div class="genie-card">
          <div class="panel-head">
            <h2>{{ t.profiles.heading }}</h2>
            <div style="display: flex; flex-wrap: wrap; gap: 8px; align-items: center">
              <label class="inline-select">
                <span>{{ t.flags.snapshotLabel }}:</span>
                <select v-model="selectedSnapshot">
                  <option v-for="snap in snapshots" :key="snap.snapshot_id" :value="snap.snapshot_id">
                    {{ snap.snapshot_id }}
                  </option>
                </select>
              </label>
              <button
                v-if="routeProfile"
                type="button"
                class="genie-btn"
                @click="downloadRoutePacket(routeProfile.route_id, 'pdf')"
              >
                {{ t.profiles.committeePacketPdf }} ({{ t.profiles.linePrefix }} {{ routeProfile.route_id }}, {{ locale }})
              </button>
              <button
                v-if="routeProfile"
                type="button"
                class="genie-btn-secondary"
                @click="downloadRoutePacket(routeProfile.route_id, 'md')"
              >
                {{ t.profiles.packetMd }}
              </button>
            </div>
          </div>

          <div class="route-chips" role="group" :aria-label="t.profiles.selectRoute">
            <button
              v-for="r in routes"
              :key="r.route_id"
              type="button"
              class="genie-chip"
              :class="{ 'chip-selected': selectedRouteId === r.route_id }"
              @click="loadRouteProfile(r.route_id)"
            >
              {{ t.profiles.linePrefix }} {{ r.route_id }}
              <span v-if="r.data_status === 'insufficient_evidence'" class="dot-danger" aria-label="Stale GPS">!</span>
            </button>
          </div>

          <div v-if="routeProfile" class="profile-detail">
            <h3>{{ t.profiles.linePrefix }} {{ routeProfile.route_id }} — {{ localizedRouteName(routeProfile) }}</h3>
            <p class="muted-line">{{ routeProfile.corridor_summary }}</p>

            <p v-if="routeProfile.jurisdiction_note" class="placeholder-note">
              {{ routeProfile.jurisdiction_note }}
            </p>

            <div class="kpi-grid">
              <div class="kpi-box">
                <span>{{ t.profiles.scheduledHeadway }}</span>
                <strong>{{ routeProfile.scheduled_headway_min }} min</strong>
              </div>
              <div class="kpi-box">
                <span>{{ t.profiles.observedHeadway }}</span>
                <strong>
                  {{ routeProfile.observed_headway_min !== null ? `${routeProfile.observed_headway_min} min` : "N/A" }}
                </strong>
              </div>
              <div class="kpi-box">
                <span>{{ t.profiles.headwayVariance }}</span>
                <strong>
                  {{ routeProfile.headway_variance_pct !== null ? `${routeProfile.headway_variance_pct}%` : "N/A" }}
                </strong>
              </div>
              <div class="kpi-box">
                <span>{{ t.profiles.peakDelay }}</span>
                <strong>
                  {{ routeProfile.mean_peak_delay_min !== null ? `${routeProfile.mean_peak_delay_min} min` : "N/A" }}
                </strong>
              </div>
              <div class="kpi-box">
                <span>{{ t.profiles.gpsStatus }}</span>
                <strong
                  :class="routeProfile.data_status === 'insufficient_evidence' ? 'text-danger' : 'text-ok'"
                >
                  {{
                    routeProfile.data_status === "insufficient_evidence"
                      ? `${t.profiles.insufficientEvidence} (${routeProfile.gps_age_hours ?? "?"}h / ${routeProfile.gps_coverage_pct}%)`
                      : `${t.profiles.sufficientData} (${routeProfile.gps_age_hours}h / ${routeProfile.gps_coverage_pct}%)`
                  }}
                </strong>
              </div>
              <div class="kpi-box">
                <span>{{ t.profiles.complaints30d }}</span>
                <strong>{{ routeProfile.complaints_30d_total }}</strong>
              </div>
            </div>

            <h4>{{ t.profiles.stopsHeading }}</h4>
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th>{{ t.profiles.stopIdCol }}</th>
                    <th>{{ t.profiles.nameCol }}</th>
                    <th>{{ t.profiles.coordsCol }}</th>
                    <th>{{ t.profiles.scopeCol }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="st in routeProfile.stops" :key="st.stop_id">
                    <td><code>{{ st.stop_id }}</code></td>
                    <td>{{ localizedStopName(st) }}</td>
                    <td><code>{{ st.lat.toFixed(4) }}, {{ st.lon.toFixed(4) }}</code></td>
                    <td>
                      <span
                        class="genie-badge"
                        :class="st.inside_pristina_jurisdiction ? 'genie-badge-grounded' : 'genie-badge-abstained'"
                      >
                        {{ st.inside_pristina_jurisdiction ? t.profiles.inJurisdiction : t.profiles.outsideJurisdiction }}
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div v-if="snapshotDiff" style="margin-top: 16px; padding-top: 12px; border-top: 1px solid var(--genie-border)">
            <h4>{{ t.profiles.snapshotDeltaHeading }} ({{ snapshotDiff.from_snapshot_id }} -> {{ snapshotDiff.to_snapshot_id }})</h4>
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th>{{ t.profiles.colLine }}</th>
                    <th>{{ t.profiles.colStatusChange }}</th>
                    <th>{{ t.profiles.colDeltaHeadway }}</th>
                    <th>{{ t.profiles.colDeltaDelay }}</th>
                    <th>{{ t.profiles.colDeltaComplaints }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="d in snapshotDiff.route_deltas" :key="d.route_id">
                    <td><strong>{{ t.profiles.linePrefix }} {{ d.route_id }}</strong></td>
                    <td>{{ d.from_data_status }} -> {{ d.to_data_status }}</td>
                    <td>{{ d.delta_headway_variance_pct !== null ? `${d.delta_headway_variance_pct > 0 ? "+" : ""}${d.delta_headway_variance_pct}%` : "N/A" }}</td>
                    <td>{{ d.delta_peak_delay_min !== null ? `${d.delta_peak_delay_min > 0 ? "+" : ""}${d.delta_peak_delay_min} min` : "N/A" }}</td>
                    <td>
                      {{
                        d.delta_complaints_30d === null
                          ? t.profiles.suppressedShort
                          : d.delta_complaints_30d > 0
                            ? `+${d.delta_complaints_30d}`
                            : d.delta_complaints_30d
                      }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      <!-- Tab 4: Resident Feedback Dashboard (Optional) -->
      <section v-show="activeTab === 'feedback'" class="tab-panel">
        <div v-if="feedbackData" class="genie-card">
          <div class="panel-head">
            <h2>{{ t.feedback.heading }}</h2>
            <span class="genie-badge genie-badge-abstained">{{ t.feedback.optionalBadge }}</span>
          </div>

          <p class="placeholder-note">{{ feedbackData.underreporting_caveat }}</p>
          <p class="muted-line">
            {{ t.feedback.suppressionNotice }} ({{ t.feedback.suppressedCellsLabel }}: {{ feedbackData.suppressed_cell_count }}, k = {{ feedbackData.suppression_k }})
          </p>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>{{ t.feedback.neighborhoodCol }}</th>
                  <th>{{ t.feedback.themeCol }}</th>
                  <th>{{ t.feedback.countCol }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="cell in feedbackData.cells" :key="`${cell.neighborhood_id}-${cell.theme_id}`">
                  <td>{{ cell.neighborhood_label }}</td>
                  <td>{{ localizedTheme(cell) }}</td>
                  <td>
                    <span
                      class="genie-badge"
                      :class="cell.suppressed ? 'genie-badge-abstained' : 'genie-badge-grounded'"
                    >
                      {{ cell.display_value }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="social-box">
            <div class="panel-head">
              <h3>{{ t.feedback.socialHeading }}</h3>
              <span class="genie-badge genie-badge-danger">{{ feedbackData.social_media_sentiment.data_origin }}</span>
            </div>
            <p class="muted-line">{{ feedbackData.social_media_sentiment.caveat }}</p>
            <ul class="social-list">
              <li v-for="item in feedbackData.social_media_sentiment.items" :key="item.corridor_or_area">
                <strong>{{ item.corridor_or_area }}</strong> ({{ item.mention_band }}): {{ item.topic }} — {{ item.tone_summary }}
              </li>
            </ul>
          </div>
        </div>
      </section>
    </main>

    <footer class="genie-footer">
      <p><strong>{{ t.footnote }}</strong></p>
      <p>{{ t.syntheticNote }} • Apache-2.0 • GENIE.AI + OPEA Sovereign Municipal Stack</p>
    </footer>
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
  gap: 12px;
  align-items: flex-end;
}
.ctrl-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 0.86rem;
  font-weight: 600;
}
.inline-select select,
.disp-form select,
.disp-form input,
.threshold-grid input {
  padding: 8px 11px;
  border-radius: 9px;
  border: 1px solid var(--genie-border);
  font-size: 0.92rem;
  background: var(--genie-surface);
  color: var(--genie-text);
}
.corridor-svg {
  width: 100%;
  max-width: 780px;
  height: auto;
  border: 1px solid rgba(15, 23, 42, 0.25);
  border-radius: 12px;
  display: block;
  box-shadow: 0 8px 22px rgba(15, 23, 42, 0.14);
}
.tab-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.scope-card {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}
.toggle-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  cursor: pointer;
}
.muted-line {
  display: block;
  color: var(--genie-text-muted);
  font-size: 0.9rem;
  margin-top: 2px;
}
.panel-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.panel-head h2,
.panel-head h3 {
  margin: 0;
  font-size: 1.15rem;
}
.inline-select {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.9rem;
  font-weight: 600;
}
.placeholder-note {
  background: var(--genie-surface-alt);
  border-left: 4px solid var(--genie-primary);
  padding: 8px 12px;
  border-radius: 6px;
  font-size: 0.92rem;
  margin: 8px 0 12px;
}
.threshold-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 10px;
  align-items: end;
}
.threshold-grid label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 0.88rem;
  font-weight: 600;
}
.threshold-submit {
  display: flex;
  align-items: flex-end;
}
.flag-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.flag-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}
.flag-head h3 {
  margin: 6px 0 0;
  font-size: 1.05rem;
}
.meta-code {
  margin-left: 8px;
  font-family: var(--genie-mono);
  font-size: 0.8rem;
  color: var(--genie-text-muted);
}
.brief-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.rule-text {
  margin: 8px 0;
}
.metrics-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 8px 0;
}
.metric-pill {
  background: var(--genie-surface-alt);
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  padding: 5px 10px;
  font-size: 0.85rem;
  display: flex;
  flex-direction: column;
}
.metric-key {
  color: var(--genie-text-muted);
  font-family: var(--genie-mono);
  font-size: 0.78rem;
}
.caveat-line {
  font-size: 0.86rem;
  color: var(--genie-text-muted);
  margin: 8px 0;
}
.disposition-box {
  border-top: 1px solid var(--genie-border);
  padding-top: 10px;
  margin-top: 10px;
}
.disposition-box h4 {
  margin: 0 0 6px;
  font-size: 0.96rem;
}
.current-disp {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 6px 0;
}
.analyst-warn {
  color: var(--genie-warn-text);
  background: var(--genie-warn-bg);
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 0.88rem;
}
.disp-form {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}
.disp-form input {
  flex: 1;
  min-width: 200px;
}
.disp-feedback {
  margin: 6px 0 0;
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--genie-primary);
}
.route-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}
.chip-selected {
  background: var(--genie-primary);
  color: var(--genie-primary-text);
  border-color: var(--genie-primary);
}
.dot-danger {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--genie-danger-text);
  color: #ffffff;
  font-size: 0.75rem;
  font-weight: 700;
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: 10px;
  margin: 12px 0;
}
.kpi-box {
  background: var(--genie-surface-alt);
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.kpi-box span {
  font-size: 0.84rem;
  color: var(--genie-text-muted);
}
.kpi-box strong {
  font-size: 1.05rem;
}
.text-danger {
  color: var(--genie-danger-text);
}
.text-ok {
  color: var(--genie-success-text);
}
.social-box {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--genie-border);
}
.social-list {
  margin: 8px 0 0;
  padding-left: 20px;
}
.social-list li {
  margin-bottom: 6px;
}
.oidc-input {
  flex: 1 1 220px;
  min-width: 0;
  max-width: 100%;
  padding: 0.45rem 0.65rem;
  border-radius: 8px;
  border: 1px solid var(--genie-border);
}
.rev-select {
  padding: 6px 8px;
  border-radius: 8px;
  border: 1px solid var(--genie-border);
  font-size: 0.85rem;
  background: var(--genie-surface);
  color: var(--genie-text);
  max-width: 100%;
}
@media (max-width: 720px) {
  .tab-btn {
    flex: 1 1 100%;
    text-align: left;
  }
  .disp-form input {
    min-width: 0;
    width: 100%;
  }
  .inline-select {
    flex-wrap: wrap;
  }
  .threshold-grid {
    grid-template-columns: 1fr;
  }
}
</style>
