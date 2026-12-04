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
  complaints_30d_total: number;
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
  complaints_by_neighborhood: Record<string, number>;
  stops: BusStopItem[];
  evidence_doc_ids: string[];
  jurisdiction_note: string | null;
  underreporting_caveat: string;
}

interface DispositionRecord {
  audit_id: number;
  flag_id: string;
  status: string;
  note: string;
  actor_sub: string;
  actor_name: string;
  recorded_at: string;
}

interface RouteFlagItem {
  flag_id: string;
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

const locale = ref<PristinaLocale>("sq");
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

// Optional Resident Feedback Dashboard state.
const feedbackData = ref<FeedbackDashboardData | null>(null);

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

async function submitDisposition(flagId: string) {
  const draft = dispositionDrafts[flagId];
  if (!draft || !draft.note.trim()) {
    dispositionFeedback[flagId] = "Enter a planner rationale note before recording.";
    return;
  }
  dispositionFeedback[flagId] = "";
  try {
    const res = await client.postJson<{
      current_disposition: DispositionRecord;
      audit_entries_total: number;
    }>(`/api/domain/pristina/flags/${encodeURIComponent(flagId)}/disposition`, {
      status: draft.status,
      note: draft.note.trim(),
    });
    const target = flags.value.find((f) => f.flag_id === flagId);
    if (target) {
      target.disposition = res.current_disposition;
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
    const resp = await fetch(
      `/api/domain/pristina/flags/${encodeURIComponent(flagId)}/brief?format=${format}`,
      { headers: client.headers() },
    );
    if (!resp.ok) {
      throw new Error(`Brief export failed (HTTP ${resp.status}): ${await resp.text()}`);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${flagId}-brief.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (err) {
    flagError.value = err instanceof Error ? err.message : String(err);
  }
}

async function loadFeedbackDashboard() {
  feedbackData.value = await client.getJson<FeedbackDashboardData>("/api/domain/pristina/feedback/dashboard");
}

async function loadAllDomainData() {
  await Promise.all([loadRoutesAndProfile(), loadFlags(), loadFeedbackDashboard()]);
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

function localizedTheme(cell: FeedbackCell): string {
  if (locale.value === "sq") return cell.theme_label_sq;
  if (locale.value === "sr") return cell.theme_label_sr;
  return cell.theme_label_en;
}

function flagBadgeClass(flagType: string): string {
  if (flagType === "insufficient_evidence") return "genie-badge-danger";
  if (flagType === "demand_mismatch") return "genie-badge-abstained";
  return "genie-badge-grounded";
}

watch(selectedSnapshot, () => {
  if (signedInActor.value) {
    void loadRoutesAndProfile();
    void loadFlags();
  }
});

onMounted(() => {
  void signInAs("mobility_planner");
});
</script>

<template>
  <div class="genie-shell">
    <header class="genie-header">
      <div>
        <div class="top-badges">
          <span class="genie-badge genie-badge-grounded">{{ t.staffBadge }}</span>
          <span class="genie-badge genie-badge-abstained">BUILT_SYNTHETIC</span>
        </div>
        <h1>{{ t.title }}</h1>
        <p class="genie-subtitle">{{ t.subtitle }}</p>
      </div>

      <div class="header-controls">
        <label class="ctrl-group">
          <span>{{ t.languageLabel }}</span>
          <select v-model="locale" aria-label="Language selector">
            <option value="sq">Shqip (sq)</option>
            <option value="sr">Српски / Srpski (sr)</option>
            <option value="en">English (en)</option>
          </select>
        </label>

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
      <strong>{{ t.preparatoryBanner }}</strong>
    </div>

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
          placeholder="Keycloak OIDC Bearer JWT (production)"
          aria-label="Keycloak OIDC Bearer JWT"
          style="min-width: 18rem; padding: 0.45rem 0.65rem"
        />
        <button type="button" class="genie-btn-secondary" @click="signInWithOidcBearer">
          Sign in with OIDC Bearer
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
            Read-only analyst preview (/flags/preview): results are not persisted to the shared flag table.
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
                <span class="meta-code">{{ flag.flag_id }}</span>
                <h3>{{ flag.location_label }}</h3>
              </div>
              <div class="brief-actions">
                <button type="button" class="genie-btn-secondary" @click="downloadBrief(flag.flag_id, 'md')">
                  {{ t.flags.downloadMd }}
                </button>
                <button type="button" class="genie-btn" @click="downloadBrief(flag.flag_id, 'pdf')">
                  {{ t.flags.downloadPdf }}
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

              <p v-if="activeRole === 'mobility_analyst'" class="analyst-warn">
                {{ t.flags.analystReadOnlyNote }}
              </p>

              <form
                v-if="dispositionDrafts[flag.flag_id]"
                class="disp-form"
                @submit.prevent="submitDisposition(flag.flag_id)"
              >
                <select v-model="dispositionDrafts[flag.flag_id]!.status" :aria-label="t.flags.statusLabel">
                  <option value="acknowledged">{{ t.flags.statuses.acknowledged }}</option>
                  <option value="scheduled_for_review">{{ t.flags.statuses.scheduled_for_review }}</option>
                  <option value="needs_field_check">{{ t.flags.statuses.needs_field_check }}</option>
                  <option value="dismissed">{{ t.flags.statuses.dismissed }}</option>
                </select>
                <input
                  v-model="dispositionDrafts[flag.flag_id]!.note"
                  type="text"
                  :placeholder="t.flags.notePlaceholder"
                  aria-label="Planner disposition rationale"
                />
                <button type="submit" class="genie-btn-secondary">{{ t.flags.saveDisposition }}</button>
              </form>
              <p v-if="dispositionFeedback[flag.flag_id]" class="disp-feedback" role="status">
                {{ dispositionFeedback[flag.flag_id] }}
              </p>
            </div>
          </article>
        </div>
      </section>

      <!-- Tab 3: Deterministic Route Profiles (MVP) -->
      <section v-show="activeTab === 'profiles'" class="tab-panel">
        <div class="genie-card">
          <div class="panel-head">
            <h2>{{ t.profiles.heading }}</h2>
            <label class="inline-select">
              <span>{{ t.flags.snapshotLabel }}:</span>
              <select v-model="selectedSnapshot">
                <option v-for="snap in snapshots" :key="snap.snapshot_id" :value="snap.snapshot_id">
                  {{ snap.snapshot_id }}
                </option>
              </select>
            </label>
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
              Line {{ r.route_id }}
              <span v-if="r.data_status === 'insufficient_evidence'" class="dot-danger" aria-label="Stale GPS">!</span>
            </button>
          </div>

          <div v-if="routeProfile" class="profile-detail">
            <h3>Line {{ routeProfile.route_id }} — {{ localizedRouteName(routeProfile) }}</h3>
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
                    <th>Stop ID</th>
                    <th>Name</th>
                    <th>Coordinates (WGS84)</th>
                    <th>Scope</th>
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
            {{ t.feedback.suppressionNotice }} (Suppressed cells: {{ feedbackData.suppressed_cell_count }}, k = {{ feedbackData.suppression_k }})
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
.ctrl-group select,
.inline-select select,
.disp-form select,
.disp-form input,
.threshold-grid input {
  padding: 7px 10px;
  border-radius: 8px;
  border: 1px solid var(--genie-border);
  font-size: 0.95rem;
  background: var(--genie-surface);
  color: var(--genie-text);
}
.tab-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}
.tab-btn {
  border: 1px solid var(--genie-border);
  background: var(--genie-surface);
  color: var(--genie-text);
  border-radius: 8px;
  padding: 9px 14px;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
}
.tab-btn.active {
  background: var(--genie-primary);
  color: var(--genie-primary-text);
  border-color: var(--genie-primary);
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
.table-wrap {
  overflow-x: auto;
  margin-top: 8px;
}
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
}
.data-table th,
.data-table td {
  text-align: left;
  padding: 8px 10px;
  border-bottom: 1px solid var(--genie-border);
}
.data-table th {
  background: var(--genie-surface-alt);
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
</style>
