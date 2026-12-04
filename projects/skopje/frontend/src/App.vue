<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { GenieBffClient, GenieChatPanel } from "@genai-cities/genie-ui";
import { SKOPJE_LOCALES, type SkopjeLang } from "./locales.ts";

interface CandidateParcel {
  parcel_id: string;
  ko_display: string;
  kp: string;
  municipality_id: string;
  street_address: string;
  lon: number;
  lat: number;
}

interface ProposedCadastreAction {
  action_type: string;
  tree_ids?: string[];
  requested_count?: number;
  species_canonical: string;
  dbh_cm?: number | null;
  ko_display?: string;
  kp?: string;
  source_locator?: string;
}

interface ProposedObligationAction {
  action_type: string;
  required_trees: number;
  species_canonical: string;
  due_date?: string | null;
  ko_display: string;
  kp: string;
  source_locator?: string;
}

interface ProposalItem {
  proposal_id: string;
  extraction_id: string;
  permit_no: string;
  issuing_authority: string;
  status: string;
  cadastre_version: number;
  committed_cadastre_version: number | null;
  extraction_method: string;
  base_confidence: number;
  cadastral_municipality_ko: string | null;
  parcel_kp: string | null;
  municipality_id: string;
  municipality_name: string;
  candidate_parcels: CandidateParcel[];
  uncertainty_flags: string[];
  uncertainty_reasons: string[];
  crs_info?: {
    source_crs: string;
    target_crs: string;
    crs_pipeline: string;
    uncertainty_m: number | null;
  };
  proposed_cadastre_actions: ProposedCadastreAction[];
  proposed_obligation_actions: ProposedObligationAction[];
  redacted_text: string;
  redaction_log: Array<{ field: string; replacement: string }>;
  source_units: Array<{ locator: string; text: string }>;
  reviewer_note?: string | null;
}

interface ObligationItem {
  obligation_id: string;
  permit_no: string;
  issuing_authority: string;
  municipality_id: string;
  municipality_name_mk: string;
  municipality_name_sq: string;
  municipality_name_en: string;
  ko_display: string;
  kp: string;
  required_trees: number;
  verified_trees: number;
  species_canonical: string;
  due_date: string | null;
  status: string;
  lon: number;
  lat: number;
  counted_in_official_cadastre: boolean;
}

interface SpatialNearResult {
  query: { lon: number; lat: number; radius_m: number };
  cadastre_trees: Array<{
    tree_id: string;
    ko_display: string;
    kp: string;
    species_canonical: string;
    dbh_cm: number;
    status: string;
    distance_m: number;
  }>;
  green_zones: Array<{
    zone_id: string;
    name: string;
    zone_type: string;
    area_m2: number;
    distance_m: number;
    inside_zone: boolean;
  }>;
  obligations: Array<{
    obligation_id: string;
    permit_no: string;
    ko_display: string;
    kp: string;
    required_trees: number;
    species_canonical: string;
    due_date: string | null;
    status: string;
    distance_m: number;
  }>;
  related_document_ids: string[];
  summary: {
    active_trees_within_radius: number;
    removed_trees_within_radius: number;
    green_zones_within_radius: number;
    obligations_within_radius: number;
    planned_obligation_trees_within_radius: number;
  };
}

interface MunicipalityImpactRow {
  municipality_id: string;
  name_mk: string;
  name_mk_latn: string;
  name_sq: string;
  name_en: string;
  uhi_delta_c: number;
  biotope_canopy_pct: number;
  active_cadastre_trees: number;
  removed_cadastre_trees: number;
  unfulfilled_obligation_trees: number;
  overdue_obligation_trees: number;
  priority_score: number;
  priority_tier: string;
  flag_reasons: string[];
}

interface ImpactResponse {
  data_layer_badge: string;
  cadastre_version: number;
  disclaimer: string;
  municipalities: MunicipalityImpactRow[];
}

const client = new GenieBffClient("");
const lang = ref<SkopjeLang>("mk");
const activeRole = ref<"cadastre_approver" | "cadastre_reviewer" | "gis_planner">("cadastre_approver");
const activeTab = ref<"review" | "query" | "obligations" | "impact">("review");
const cadastreVersion = ref<number>(1);
const authReady = ref(false);
const globalStatus = ref("");
const globalError = ref("");

// Extraction form state
const permitNo = ref("");
const issuingAuthority = ref("City of Skopje");
const permitText = ref("");
const extractionMethodOverride = ref<string>("");
const ocrConfidenceOverride = ref<number | null>(null);
const selectedFile = ref<File | null>(null);
const extracting = ref(false);

// Review queue state
const proposals = ref<ProposalItem[]>([]);
const selectedProposalId = ref<string | null>(null);
const editKo = ref("");
const verifyOcr = ref(false);
const reviewerNote = ref("");
const decisionFeedback = ref("");
const decisionError = ref("");

// Spatial + Chat state
const spatialLon = ref(21.4092);
const spatialLat = ref(42.0021);
const spatialRadius = ref(1200);
const spatialResult = ref<SpatialNearResult | null>(null);
const chatPanelRef = ref<InstanceType<typeof GenieChatPanel> | null>(null);

// Obligations state
const obligations = ref<ObligationItem[]>([]);
const obligationFilter = ref<string>("all");

// Analytics state
const impactData = ref<ImpactResponse | null>(null);
const oidcBearerInput = ref("");

const copy = computed(() => SKOPJE_LOCALES[lang.value]);

const selectedProposal = computed(() =>
  proposals.value.find((p) => p.proposal_id === selectedProposalId.value) ?? proposals.value[0] ?? null,
);

const filteredObligations = computed(() => {
  if (obligationFilter.value === "all") return obligations.value;
  return obligations.value.filter((o) => o.status === obligationFilter.value);
});

const obligationStats = computed(() => ({
  planned: obligations.value.filter((o) => o.status === "planned").length,
  executed: obligations.value.filter((o) => o.status === "executed").length,
  verified: obligations.value.filter((o) => o.status === "verified").length,
  overdue: obligations.value.filter((o) => o.status === "overdue").length,
  excludedTrees: obligations.value
    .filter((o) => !o.counted_in_official_cadastre)
    .reduce((acc, o) => acc + o.required_trees, 0),
}));

function munName(row: { name_mk?: string; name_sq?: string; name_en?: string; municipality_name_mk?: string; municipality_name_sq?: string; municipality_name_en?: string }): string {
  if (lang.value === "mk") return row.name_mk ?? row.municipality_name_mk ?? "";
  if (lang.value === "sq") return row.name_sq ?? row.municipality_name_sq ?? "";
  return row.name_en ?? row.municipality_name_en ?? "";
}

async function authenticateAs(role: "cadastre_approver" | "cadastre_reviewer" | "gis_planner") {
  globalError.value = "";
  try {
    activeRole.value = role;
    const staffNames: Record<string, string> = {
      cadastre_approver: "Elena (Approver)",
      cadastre_reviewer: "Elena (PE Parks Reviewer)",
      gis_planner: "City of Skopje GIS Planner",
    };
    await client.mintDevToken(role, staffNames[role]);
    authReady.value = true;
    await refreshAll();
  } catch (err) {
    globalError.value = err instanceof Error ? err.message : String(err);
  }
}

async function authenticateWithOidcBearer() {
  globalError.value = "";
  try {
    const ctx = await client.authenticateWithBearer(oidcBearerInput.value);
    if (ctx.roles.includes("cadastre_approver")) activeRole.value = "cadastre_approver";
    else if (ctx.roles.includes("cadastre_reviewer")) activeRole.value = "cadastre_reviewer";
    else activeRole.value = "gis_planner";
    oidcBearerInput.value = "";
    authReady.value = true;
    await refreshAll();
  } catch (err) {
    globalError.value = err instanceof Error ? err.message : String(err);
  }
}

async function refreshAll() {
  if (!authReady.value) return;
  try {
    const [propRes, oblRes, impRes] = await Promise.all([
      client.getJson<{ cadastre_version: number; proposals: ProposalItem[] }>("/api/domain/skopje/proposals"),
      client.getJson<{ cadastre_version: number; obligations: ObligationItem[] }>("/api/domain/skopje/obligations"),
      client.getJson<ImpactResponse>("/api/domain/skopje/analytics/cumulative-impact"),
    ]);
    cadastreVersion.value = propRes.cadastre_version;
    proposals.value = propRes.proposals;
    obligations.value = oblRes.obligations;
    impactData.value = impRes;
    if (selectedProposal.value) {
      syncProposalEditor(selectedProposal.value);
    }
  } catch (err) {
    globalError.value = err instanceof Error ? err.message : String(err);
  }
}

function syncProposalEditor(prop: ProposalItem) {
  selectedProposalId.value = prop.proposal_id;
  editKo.value = prop.cadastral_municipality_ko ?? "";
  verifyOcr.value = !prop.uncertainty_flags.includes("low_confidence_ocr");
  reviewerNote.value = prop.reviewer_note ?? "";
}

function loadSample(kind: "ambiguous" | "albanian" | "ocr") {
  selectedFile.value = null;
  decisionError.value = "";
  decisionFeedback.value = "";
  if (kind === "ambiguous") {
    permitNo.value = "SKP-2026-AMB-1234";
    issuingAuthority.value = "City of Skopje";
    extractionMethodOverride.value = "";
    ocrConfidenceOverride.value = null;
    permitText.value =
      "Одобрение за сеча на 2 дрвја липа (обем на стебло 94.25 cm) на КП 1234/1. Задолжително заменско садење: 6 дрвја до 2027-06-30. Инвеститор: Марко Петровски, ЕМБГ 1204985450012.";
  } else if (kind === "albanian") {
    permitNo.value = "SKP-2026-SQ-510";
    issuingAuthority.value = "City of Skopje";
    extractionMethodOverride.value = "";
    ocrConfidenceOverride.value = null;
    permitText.value =
      "Leje për prerje të 1 pemëve rrapi (perimetri 125.66 cm) në KK Çair 1, PK 510/2. Mbjellje kompensuese e detyrueshme: 4 pemë deri 2027-09-15. Investitor: Arben Krasniqi.";
  } else {
    permitNo.value = "SKP-2026-OCR-882";
    issuingAuthority.value = "City of Skopje";
    extractionMethodOverride.value = "ocr";
    ocrConfidenceOverride.value = 0.54;
    permitText.value =
      "Одобрение за сеча на 1 дрво липа на КО Аеродром, КП 882/3. Заменско садење: 3 дрвја до 2027-10-01.";
  }
}

function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  selectedFile.value = input.files?.[0] ?? null;
}

async function submitExtractionAndMatch() {
  extracting.value = true;
  decisionError.value = "";
  decisionFeedback.value = "";
  try {
    let ext: { extraction_id: string; permit_no: string; duplicate_detected?: boolean };
    if (selectedFile.value) {
      const form = new FormData();
      form.append("file", selectedFile.value);
      if (permitNo.value.trim()) form.append("permit_no", permitNo.value.trim());
      if (issuingAuthority.value.trim()) form.append("issuing_authority", issuingAuthority.value.trim());
      form.append("language", lang.value);
      const resp = await fetch("/api/domain/skopje/documents/extract", {
        method: "POST",
        headers: client.headers(),
        body: form,
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}: ${await resp.text()}`);
      ext = (await resp.json()) as { extraction_id: string; permit_no: string; duplicate_detected?: boolean };
    } else {
      const payload: Record<string, unknown> = {
        permit_no: permitNo.value.trim() || undefined,
        issuing_authority: issuingAuthority.value.trim() || "City of Skopje",
        language: lang.value,
        text: permitText.value,
      };
      if (extractionMethodOverride.value) payload.extraction_method_override = extractionMethodOverride.value;
      if (ocrConfidenceOverride.value !== null) payload.ocr_confidence_override = ocrConfidenceOverride.value;
      ext = await client.postJson("/api/domain/skopje/documents/extract", payload);
    }

    const matched = await client.postJson<ProposalItem>(
      `/api/domain/skopje/extractions/${encodeURIComponent(ext.extraction_id)}/match`,
      {},
    );
    decisionFeedback.value = `Matched ${matched.permit_no} -> ${matched.proposal_id} (flags: ${matched.uncertainty_flags.join(", ") || "none"}).`;
    await refreshAll();
    syncProposalEditor(matched);
  } catch (err) {
    decisionError.value = err instanceof Error ? err.message : String(err);
  } finally {
    extracting.value = false;
  }
}

async function runDecision(action: "edit" | "approve" | "reject") {
  const prop = selectedProposal.value;
  if (!prop) return;
  decisionError.value = "";
  decisionFeedback.value = "";
  try {
    const edits: Record<string, unknown> = {};
    if (action === "edit") {
      if (editKo.value.trim()) edits.cadastral_municipality_ko = editKo.value.trim();
      if (verifyOcr.value) edits.verify_low_confidence_ocr = true;
    }
    const updated = await client.postJson<ProposalItem>(
      `/api/domain/skopje/proposals/${encodeURIComponent(prop.proposal_id)}/decision`,
      {
        action,
        expected_cadastre_version: prop.cadastre_version,
        edits,
        reviewer_note: reviewerNote.value || undefined,
      },
    );
    decisionFeedback.value = `Action '${action}' succeeded on ${updated.proposal_id} (status: ${updated.status}).`;
    await refreshAll();
    syncProposalEditor(updated);
  } catch (err) {
    decisionError.value = err instanceof Error ? err.message : String(err);
  }
}

async function downloadGeoJson() {
  globalError.value = "";
  try {
    const resp = await fetch("/api/domain/skopje/cadastre/export.geojson", {
      headers: client.headers(),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}: ${await resp.text()}`);
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `skopje-green-cadastre-v${cadastreVersion.value}.geojson`;
    a.click();
    URL.revokeObjectURL(url);
    globalStatus.value = `Exported RFC 7946 GeoJSON (version ${cadastreVersion.value}).`;
  } catch (err) {
    globalError.value = err instanceof Error ? err.message : String(err);
  }
}

function setSpatialPreset(lon: number, lat: number, radius = 1200) {
  spatialLon.value = lon;
  spatialLat.value = lat;
  spatialRadius.value = radius;
  void runSpatialLookup();
}

async function runSpatialLookup() {
  globalError.value = "";
  try {
    spatialResult.value = await client.getJson<SpatialNearResult>(
      `/api/domain/skopje/spatial/near?lon=${encodeURIComponent(String(spatialLon.value))}&lat=${encodeURIComponent(String(spatialLat.value))}&r=${encodeURIComponent(String(spatialRadius.value))}`,
    );
  } catch (err) {
    globalError.value = err instanceof Error ? err.message : String(err);
  }
}

async function askGenieAboutSite() {
  if (!spatialResult.value || !chatPanelRef.value) return;
  const permits = spatialResult.value.obligations.map((o) => o.permit_no).join(", ");
  const prompt = permits
    ? `What replacement planting obligations (${permits}) and approved Green Cadastre trees apply near lon ${spatialLon.value}, lat ${spatialLat.value}?`
    : `What approved Green Cadastre trees or replacement planting policies apply near lon ${spatialLon.value}, lat ${spatialLat.value}?`;
  await chatPanelRef.value.sendPrompt(prompt);
}

async function advanceObligation(obligationId: string, status: "executed" | "verified") {
  globalError.value = "";
  globalStatus.value = "";
  try {
    await client.postJson(`/api/domain/skopje/obligations/${encodeURIComponent(obligationId)}/status`, {
      status,
      note: status === "verified" ? "Verified in field inspection." : "Marked planted pending verification.",
    });
    globalStatus.value = `Updated ${obligationId} -> ${status}.`;
    await refreshAll();
  } catch (err) {
    globalError.value = err instanceof Error ? err.message : String(err);
  }
}

onMounted(async () => {
  await authenticateAs("cadastre_approver");
  await runSpatialLookup();
});
</script>

<template>
  <div class="genie-shell">
    <header class="genie-header">
      <div class="title-block">
        <span class="staff-pill">{{ copy.staffOnlyBadge }}</span>
        <h1>{{ copy.appTitle }}</h1>
        <p class="genie-subtitle">{{ copy.appSubtitle }}</p>
      </div>

      <div class="controls-bar">
        <label class="control-field">
          <span>{{ copy.langLabel }}</span>
          <select v-model="lang" class="ctrl-select" aria-label="Interface language">
            <option value="mk">Македонски (mk)</option>
            <option value="sq">Shqip (sq)</option>
            <option value="en">English (en)</option>
          </select>
        </label>

        <label class="control-field">
          <span>{{ copy.roleLabel }}</span>
          <select
            :value="activeRole"
            class="ctrl-select"
            aria-label="Active municipal staff role"
            @change="authenticateAs(($event.target as HTMLSelectElement).value as 'cadastre_approver' | 'cadastre_reviewer' | 'gis_planner')"
          >
            <option value="cadastre_approver">{{ copy.roles.cadastre_approver }}</option>
            <option value="cadastre_reviewer">{{ copy.roles.cadastre_reviewer }}</option>
            <option value="gis_planner">{{ copy.roles.gis_planner }}</option>
          </select>
        </label>

        <div class="version-box">
          <span class="version-label">{{ copy.cadastreVersionLabel }}: <strong>v{{ cadastreVersion }}</strong></span>
          <button type="button" class="genie-btn-secondary" @click="downloadGeoJson">
            {{ copy.downloadGeoJson }}
          </button>
        </div>
      </div>
    </header>

    <div class="genie-banner" role="note">
      {{ copy.governanceBanner }}
    </div>

    <p v-if="globalStatus" class="status-ok" role="status">{{ globalStatus }}</p>
    <p v-if="globalError" class="status-err" role="alert">{{ globalError }}</p>

    <section v-if="!authReady" class="genie-card" style="margin-bottom: 1rem">
      <div style="display: flex; flex-wrap: wrap; gap: 0.65rem; align-items: center">
        <input
          v-model="oidcBearerInput"
          type="password"
          placeholder="Keycloak OIDC Bearer JWT (production)"
          aria-label="Keycloak OIDC Bearer JWT"
          style="min-width: 18rem; padding: 0.45rem 0.65rem"
        />
        <button type="button" class="genie-btn" @click="authenticateWithOidcBearer">
          Sign in with OIDC Bearer
        </button>
      </div>
    </section>

    <nav class="tab-bar" aria-label="Workspace sections">
      <button
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === 'review' }"
        @click="activeTab = 'review'"
      >
        {{ copy.tabs.review }}
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === 'query' }"
        @click="activeTab = 'query'"
      >
        {{ copy.tabs.query }}
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === 'obligations' }"
        @click="activeTab = 'obligations'"
      >
        {{ copy.tabs.obligations }}
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === 'impact' }"
        @click="activeTab = 'impact'"
      >
        {{ copy.tabs.impact }}
      </button>
    </nav>

    <main>
      <!-- TAB 1: PERMIT EXTRACTION & EXPERT REVIEW QUEUE -->
      <section v-if="activeTab === 'review'" class="tab-grid">
        <div class="genie-card">
          <h2>{{ copy.review.extractTitle }}</h2>
          <p class="muted">{{ copy.review.extractHelp }}</p>

          <div class="sample-row">
            <button type="button" class="genie-chip" @click="loadSample('ambiguous')">
              {{ copy.review.loadSampleAmbiguous }}
            </button>
            <button type="button" class="genie-chip" @click="loadSample('albanian')">
              {{ copy.review.loadSampleAlbanian }}
            </button>
            <button type="button" class="genie-chip" @click="loadSample('ocr')">
              {{ copy.review.loadSampleOcr }}
            </button>
          </div>

          <div class="form-grid">
            <label class="field-block">
              <span>{{ copy.review.permitNoLabel }}</span>
              <input v-model="permitNo" type="text" class="txt-input" placeholder="SKP-2026-001" />
            </label>
            <label class="field-block">
              <span>{{ copy.review.authorityLabel }}</span>
              <input v-model="issuingAuthority" type="text" class="txt-input" />
            </label>
          </div>

          <label class="field-block">
            <span>{{ copy.review.textLabel }}</span>
            <textarea v-model="permitText" rows="4" class="txt-area" />
          </label>

          <label class="field-block">
            <span>{{ copy.review.fileLabel }}</span>
            <input type="file" accept=".pdf,.docx,.xlsx,.dxf,.csv,.geojson,.txt,.dwg" @change="onFileSelected" />
            <small class="muted">{{ copy.review.dwgNotice }}</small>
          </label>

          <button
            type="button"
            class="genie-btn"
            :disabled="extracting || (!permitText.trim() && !selectedFile)"
            @click="submitExtractionAndMatch"
          >
            {{ copy.review.extractAndMatchBtn }}
          </button>

          <hr class="divider" />

          <h3>{{ copy.review.queueTitle }} ({{ proposals.length }})</h3>
          <p v-if="proposals.length === 0" class="muted">{{ copy.review.noProposals }}</p>
          <ul class="queue-list">
            <li v-for="prop in proposals" :key="prop.proposal_id">
              <button
                type="button"
                class="queue-item"
                :class="{ selected: selectedProposal?.proposal_id === prop.proposal_id }"
                @click="syncProposalEditor(prop)"
              >
                <div class="queue-head">
                  <strong>{{ prop.permit_no }}</strong>
                  <span
                    class="genie-badge"
                    :class="prop.status === 'approved' ? 'genie-badge-grounded' : prop.status === 'rejected' ? 'genie-badge-danger' : 'genie-badge-abstained'"
                  >
                    {{ prop.status }}
                  </span>
                </div>
                <div class="queue-sub">
                  {{ prop.cadastral_municipality_ko || "Missing KO" }} / KP {{ prop.parcel_kp || "?" }}
                  · {{ prop.extraction_method }} ({{ Math.round(prop.base_confidence * 100) }}%)
                </div>
                <div v-if="prop.uncertainty_flags.length" class="flag-row">
                  <span v-for="flag in prop.uncertainty_flags" :key="flag" class="genie-badge genie-badge-danger">
                    {{ flag }}
                  </span>
                </div>
              </button>
            </li>
          </ul>
        </div>

        <div v-if="selectedProposal" class="genie-card">
          <div class="detail-head">
            <div>
              <h2>{{ selectedProposal.permit_no }}</h2>
              <p class="muted">
                {{ selectedProposal.proposal_id }} · {{ selectedProposal.issuing_authority }} · v{{ selectedProposal.cadastre_version }}
              </p>
            </div>
            <span
              v-if="selectedProposal.redaction_log.length"
              class="genie-badge genie-badge-grounded"
            >
              {{ copy.review.redactionBadge }} ({{ selectedProposal.redaction_log.length }})
            </span>
          </div>

          <p v-if="decisionFeedback" class="status-ok" role="status">{{ decisionFeedback }}</p>
          <p v-if="decisionError" class="status-err" role="alert">{{ decisionError }}</p>

          <div v-if="selectedProposal.uncertainty_flags.length" class="alert-box">
            <strong>{{ copy.review.uncertaintyTitle }}</strong>
            <div class="flag-row">
              <span v-for="flag in selectedProposal.uncertainty_flags" :key="flag" class="genie-badge genie-badge-danger">
                {{ flag }}
              </span>
            </div>
            <ul>
              <li v-for="reason in selectedProposal.uncertainty_reasons" :key="reason">{{ reason }}</li>
            </ul>
          </div>

          <div v-if="selectedProposal.candidate_parcels.length > 1" class="sub-box">
            <strong>{{ copy.review.candidateParcelsTitle }}</strong>
            <div class="sample-row">
              <button
                v-for="cand in selectedProposal.candidate_parcels"
                :key="cand.parcel_id"
                type="button"
                class="genie-chip"
                @click="editKo = cand.ko_display"
              >
                {{ cand.ko_display }} / KP {{ cand.kp }} ({{ cand.street_address }})
              </button>
            </div>
          </div>

          <div class="sub-box">
            <strong>{{ copy.review.sourceSnippetsTitle }}</strong>
            <div v-for="unit in selectedProposal.source_units" :key="unit.locator" class="snippet-item">
              <span class="locator-code">{{ unit.locator }}</span>
              <p>{{ unit.text }}</p>
            </div>
            <p v-if="selectedProposal.crs_info" class="muted small-note">
              CRS: {{ selectedProposal.crs_info.crs_pipeline }}
              <span v-if="selectedProposal.crs_info.uncertainty_m !== null">
                (±{{ selectedProposal.crs_info.uncertainty_m }} m)
              </span>
            </p>
          </div>

          <div class="split-diff">
            <div class="diff-col cadastre-col">
              <strong>{{ copy.review.cadastreActionsTitle }}</strong>
              <p v-if="selectedProposal.proposed_cadastre_actions.length === 0" class="muted">
                {{ copy.review.noActions }}
              </p>
              <ul v-else>
                <li v-for="(act, idx) in selectedProposal.proposed_cadastre_actions" :key="idx">
                  <code>{{ act.action_type }}</code>: {{ act.requested_count ?? 1 }} × {{ act.species_canonical }}
                  <span v-if="act.dbh_cm"> (DBH {{ act.dbh_cm }} cm)</span>
                  <span v-if="act.tree_ids?.length"> -> [{{ act.tree_ids.join(", ") }}]</span>
                </li>
              </ul>
            </div>

            <div class="diff-col obligation-col">
              <strong>{{ copy.review.obligationActionsTitle }}</strong>
              <p class="small-note">{{ copy.review.obligationExclusionNote }}</p>
              <p v-if="selectedProposal.proposed_obligation_actions.length === 0" class="muted">
                {{ copy.review.noActions }}
              </p>
              <ul v-else>
                <li v-for="(obl, idx) in selectedProposal.proposed_obligation_actions" :key="idx">
                  <code>REGISTER_PLANTING_OBLIGATION</code>: {{ obl.required_trees }} × {{ obl.species_canonical }}
                  (due {{ obl.due_date || "TBD" }}) -> status <strong>planned</strong>
                </li>
              </ul>
            </div>
          </div>

          <div v-if="selectedProposal.status === 'pending_review'" class="review-controls">
            <label class="field-block">
              <span>{{ copy.review.editKoLabel }}</span>
              <input v-model="editKo" type="text" class="txt-input" placeholder="КО Карпош 1" />
            </label>

            <label v-if="selectedProposal.uncertainty_flags.includes('low_confidence_ocr')" class="check-row">
              <input v-model="verifyOcr" type="checkbox" />
              <span>{{ copy.review.verifyOcrLabel }}</span>
            </label>

            <label class="field-block">
              <span>{{ copy.review.reviewerNoteLabel }}</span>
              <input v-model="reviewerNote" type="text" class="txt-input" />
            </label>

            <div class="action-row">
              <button type="button" class="genie-btn-secondary" @click="runDecision('edit')">
                {{ copy.review.saveEditBtn }}
              </button>
              <button type="button" class="genie-btn" @click="runDecision('approve')">
                {{ copy.review.approveBtn }}
              </button>
              <button type="button" class="danger-btn" @click="runDecision('reject')">
                {{ copy.review.rejectBtn }}
              </button>
            </div>
          </div>
        </div>
      </section>

      <!-- TAB 2: PLAIN-LANGUAGE CADASTRE CHAT + SPATIAL RADIUS LOOKUP -->
      <section v-if="activeTab === 'query'" class="stack">
        <div class="genie-card">
          <h2>{{ copy.query.spatialTitle }}</h2>
          <p class="muted">{{ copy.query.spatialHelp }}</p>

          <div class="sample-row">
            <button type="button" class="genie-chip" @click="setSpatialPreset(21.4092, 42.0021, 1200)">
              Karpoš 1 (KP 1234/1)
            </button>
            <button type="button" class="genie-chip" @click="setSpatialPreset(21.4318, 41.9968, 1200)">
              Centar 1 (KP 1234/1)
            </button>
            <button type="button" class="genie-chip" @click="setSpatialPreset(21.4414, 42.0157, 1200)">
              Čair / Çair 1 (KP 510/2)
            </button>
            <button type="button" class="genie-chip" @click="setSpatialPreset(21.4664, 41.9860, 1200)">
              Aerodrom (KP 882/3)
            </button>
          </div>

          <div class="spatial-form">
            <label class="field-block">
              <span>{{ copy.query.lonLabel }}</span>
              <input v-model.number="spatialLon" type="number" step="0.0001" class="txt-input" />
            </label>
            <label class="field-block">
              <span>{{ copy.query.latLabel }}</span>
              <input v-model.number="spatialLat" type="number" step="0.0001" class="txt-input" />
            </label>
            <label class="field-block">
              <span>{{ copy.query.radiusLabel }}</span>
              <input v-model.number="spatialRadius" type="number" min="50" max="50000" step="100" class="txt-input" />
            </label>
            <div class="spatial-btns">
              <button type="button" class="genie-btn" @click="runSpatialLookup">{{ copy.query.runRadiusBtn }}</button>
              <button
                type="button"
                class="genie-btn-secondary"
                :disabled="!spatialResult"
                @click="askGenieAboutSite"
              >
                {{ copy.query.askAboutSiteBtn }}
              </button>
            </div>
          </div>

          <div v-if="spatialResult" class="spatial-results">
            <div class="metric-strip">
              <div class="metric-box">
                <span class="metric-num">{{ spatialResult.summary.active_trees_within_radius }}</span>
                <span>{{ copy.query.nearbyTrees }}</span>
              </div>
              <div class="metric-box">
                <span class="metric-num">{{ spatialResult.summary.green_zones_within_radius }}</span>
                <span>{{ copy.query.nearbyZones }}</span>
              </div>
              <div class="metric-box">
                <span class="metric-num">{{ spatialResult.summary.obligations_within_radius }}</span>
                <span>{{ copy.query.nearbyObligations }}</span>
              </div>
              <div class="metric-box">
                <span class="metric-num">{{ spatialResult.summary.planned_obligation_trees_within_radius }}</span>
                <span>Planned Trees (Obligations)</span>
              </div>
            </div>

            <div v-if="spatialResult.obligations.length" class="sub-box">
              <strong>{{ copy.query.nearbyObligations }}</strong>
              <ul>
                <li v-for="o in spatialResult.obligations" :key="o.obligation_id">
                  <strong>{{ o.permit_no }}</strong> ({{ o.ko_display }} KP {{ o.kp }}) · {{ o.required_trees }} × {{ o.species_canonical }}
                  · status: <strong>{{ o.status }}</strong> · due {{ o.due_date || "TBD" }} · {{ o.distance_m }} m
                </li>
              </ul>
            </div>
          </div>
        </div>

        <div class="genie-card">
          <h2>{{ copy.query.chatTitle }}</h2>
          <GenieChatPanel
            ref="chatPanelRef"
            :client="client"
            :language="lang"
            :category-labels="['review_status_approved']"
            :sticky-graphs="['OKF_skopje_v1']"
            :placeholder="copy.query.chatPlaceholder"
            :suggested-prompts="copy.query.suggestedPrompts"
            :footer-note="copy.query.chatFooter"
          />
        </div>
      </section>

      <!-- TAB 3: COMPENSATORY PLANTING OBLIGATIONS REGISTER -->
      <section v-if="activeTab === 'obligations'" class="genie-card">
        <h2>{{ copy.obligations.title }}</h2>
        <div class="genie-banner">{{ copy.obligations.antiGreenwashBanner }}</div>

        <div class="metric-strip">
          <div class="metric-box">
            <span class="metric-num">{{ obligationStats.planned }}</span>
            <span>{{ copy.obligations.planned }}</span>
          </div>
          <div class="metric-box">
            <span class="metric-num">{{ obligationStats.executed }}</span>
            <span>{{ copy.obligations.executed }}</span>
          </div>
          <div class="metric-box">
            <span class="metric-num">{{ obligationStats.verified }}</span>
            <span>{{ copy.obligations.verified }}</span>
          </div>
          <div class="metric-box">
            <span class="metric-num">{{ obligationStats.overdue }}</span>
            <span>{{ copy.obligations.overdue }}</span>
          </div>
          <div class="metric-box warn-metric">
            <span class="metric-num">{{ obligationStats.excludedTrees }}</span>
            <span>{{ copy.obligations.excludedTag }}</span>
          </div>
        </div>

        <div class="sample-row">
          <button
            v-for="st in ['all', 'overdue', 'planned', 'executed', 'verified']"
            :key="st"
            type="button"
            class="genie-chip"
            :class="{ 'chip-active': obligationFilter === st }"
            @click="obligationFilter = st"
          >
            {{ st === 'all' ? copy.obligations.filterAll : st }}
          </button>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Permit</th>
                <th>Municipality</th>
                <th>KO / KP</th>
                <th>Species</th>
                <th>Required / Verified</th>
                <th>Due Date</th>
                <th>Status</th>
                <th>Cadastre State</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="obl in filteredObligations" :key="obl.obligation_id">
                <td><strong>{{ obl.permit_no }}</strong></td>
                <td>{{ munName(obl) }}</td>
                <td>{{ obl.ko_display }} / {{ obl.kp }}</td>
                <td><em>{{ obl.species_canonical }}</em></td>
                <td>{{ obl.required_trees }} / {{ obl.verified_trees }}</td>
                <td>{{ obl.due_date || "TBD" }}</td>
                <td>
                  <span
                    class="genie-badge"
                    :class="obl.status === 'verified' ? 'genie-badge-grounded' : obl.status === 'overdue' ? 'genie-badge-danger' : 'genie-badge-abstained'"
                  >
                    {{ obl.status }}
                  </span>
                </td>
                <td>
                  <span :class="obl.counted_in_official_cadastre ? 'ok-text' : 'muted'">
                    {{ obl.counted_in_official_cadastre ? copy.obligations.countedTag : copy.obligations.excludedTag }}
                  </span>
                </td>
                <td class="action-cell">
                  <button
                    v-if="obl.status === 'planned' || obl.status === 'overdue'"
                    type="button"
                    class="genie-btn-secondary small-btn"
                    @click="advanceObligation(obl.obligation_id, 'executed')"
                  >
                    {{ copy.obligations.markExecutedBtn }}
                  </button>
                  <button
                    v-if="obl.status === 'executed' || obl.status === 'planned'"
                    type="button"
                    class="genie-btn small-btn"
                    @click="advanceObligation(obl.obligation_id, 'verified')"
                  >
                    {{ copy.obligations.verifyIntoCadastreBtn }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- TAB 4: OPTIONAL 10-MUNICIPALITY CUMULATIVE IMPACT & HEAT-ISLAND VIEW -->
      <section v-if="activeTab === 'impact' && impactData" class="genie-card">
        <div class="detail-head">
          <h2>{{ copy.impact.title }}</h2>
          <span class="genie-badge genie-badge-abstained">{{ impactData.data_layer_badge }}</span>
        </div>
        <div class="genie-banner">{{ copy.impact.syntheticBadge }} — {{ impactData.disclaimer }}</div>

        <h3>{{ copy.impact.chartTitle }}</h3>
        <div class="chart-wrap">
          <svg
            :viewBox="`0 0 760 ${impactData.municipalities.length * 36 + 34}`"
            class="impact-svg"
            role="img"
            aria-label="Urban heat island delta and biotope canopy coverage across 10 Skopje municipalities"
          >
            <text x="150" y="18" font-size="12" fill="#a50e0e" font-weight="600">UHI Delta (+°C × 50px)</text>
            <text x="450" y="18" font-size="12" fill="#137333" font-weight="600">Biotope Canopy (% × 6px)</text>
            <g
              v-for="(m, idx) in impactData.municipalities"
              :key="m.municipality_id"
              :transform="`translate(0, ${30 + idx * 36})`"
            >
              <text x="6" y="18" font-size="13" fill="#111827" font-weight="600">
                {{ munName(m) }}
              </text>
              <rect
                x="150"
                y="4"
                :width="Math.round(m.uhi_delta_c * 52)"
                height="20"
                rx="4"
                fill="#c5221f"
              />
              <text :x="156 + Math.round(m.uhi_delta_c * 52)" y="19" font-size="12" fill="#111827">
                +{{ m.uhi_delta_c.toFixed(1) }}°C
              </text>
              <rect
                x="450"
                y="4"
                :width="Math.round(m.biotope_canopy_pct * 6)"
                height="20"
                rx="4"
                fill="#1e8e3e"
              />
              <text :x="456 + Math.round(m.biotope_canopy_pct * 6)" y="19" font-size="12" fill="#111827">
                {{ m.biotope_canopy_pct.toFixed(1) }}%
              </text>
            </g>
          </svg>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>{{ copy.impact.colMunicipality }}</th>
                <th>{{ copy.impact.colUhi }}</th>
                <th>{{ copy.impact.colCanopy }}</th>
                <th>{{ copy.impact.colActive }}</th>
                <th>{{ copy.impact.colRemoved }}</th>
                <th>{{ copy.impact.colUnfulfilled }}</th>
                <th>{{ copy.impact.colTier }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="m in impactData.municipalities" :key="m.municipality_id">
                <td><strong>{{ munName(m) }}</strong></td>
                <td>+{{ m.uhi_delta_c.toFixed(1) }}°C</td>
                <td>{{ m.biotope_canopy_pct.toFixed(1) }}%</td>
                <td>{{ m.active_cadastre_trees }}</td>
                <td>{{ m.removed_cadastre_trees }}</td>
                <td>{{ m.unfulfilled_obligation_trees }} ({{ m.overdue_obligation_trees }} overdue)</td>
                <td>
                  <span
                    class="genie-badge"
                    :class="m.priority_tier === 'critical' ? 'genie-badge-danger' : m.priority_tier === 'high' ? 'genie-badge-abstained' : 'genie-badge-grounded'"
                  >
                    {{ m.priority_tier }} ({{ m.priority_score }})
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </main>

    <footer class="genie-footer">
      {{ copy.footerNote }}
    </footer>
  </div>
</template>

<style scoped>
.staff-pill {
  display: inline-block;
  background: #14532d;
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
  margin-bottom: 6px;
}
.title-block {
  max-width: 640px;
}
.controls-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 10px;
}
.control-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 0.85rem;
  font-weight: 600;
}
.ctrl-select,
.txt-input,
.txt-area {
  padding: 8px 10px;
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  font-size: 0.96rem;
  font-family: inherit;
  background: var(--genie-surface);
  color: var(--genie-text);
}
.version-box {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.version-label {
  font-size: 0.85rem;
  color: var(--genie-text-muted);
}
.tab-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}
.tab-btn {
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px solid var(--genie-border);
  background: var(--genie-surface);
  color: var(--genie-text);
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
}
.tab-btn.active {
  background: var(--genie-primary);
  color: var(--genie-primary-text);
  border-color: var(--genie-primary);
}
.tab-grid {
  display: grid;
  grid-template-columns: minmax(320px, 1fr) minmax(340px, 1.2fr);
  gap: 16px;
}
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.field-block {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
  font-size: 0.9rem;
  font-weight: 600;
}
.sample-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.chip-active {
  background: var(--genie-primary);
  color: var(--genie-primary-text);
  border-color: var(--genie-primary);
}
.divider {
  border: none;
  border-top: 1px solid var(--genie-border);
  margin: 16px 0;
}
.queue-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.queue-item {
  width: 100%;
  text-align: left;
  padding: 10px 12px;
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  background: var(--genie-surface-alt);
  cursor: pointer;
}
.queue-item.selected {
  border: 2px solid var(--genie-primary);
  background: var(--genie-surface);
}
.queue-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.queue-sub {
  font-size: 0.85rem;
  color: var(--genie-text-muted);
  margin-top: 4px;
}
.flag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
}
.detail-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 10px;
}
.alert-box {
  background: var(--genie-danger-bg);
  color: var(--genie-danger-text);
  border: 1px solid #f5c2c0;
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
}
.sub-box {
  background: var(--genie-surface-alt);
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
}
.snippet-item {
  margin-top: 6px;
  padding-top: 6px;
  border-top: 1px solid var(--genie-border);
}
.locator-code {
  font-family: var(--genie-mono);
  font-size: 0.82rem;
  color: var(--genie-primary);
}
.split-diff {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 12px;
}
.diff-col {
  border-radius: 8px;
  padding: 10px 12px;
  border: 1px solid var(--genie-border);
}
.cadastre-col {
  background: #f0fdf4;
  border-color: #86efac;
}
.obligation-col {
  background: #fffbeb;
  border-color: #fcd34d;
}
.review-controls {
  border-top: 1px solid var(--genie-border);
  padding-top: 12px;
}
.check-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  font-weight: 600;
}
.action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.danger-btn {
  background: var(--genie-danger-text);
  color: #ffffff;
  border: none;
  border-radius: 8px;
  padding: 9px 15px;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
}
.spatial-form {
  display: grid;
  grid-template-columns: repeat(3, minmax(120px, 1fr)) auto;
  gap: 10px;
  align-items: end;
}
.spatial-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}
.metric-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 10px;
  margin: 12px 0;
}
.metric-box {
  background: var(--genie-surface-alt);
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  padding: 10px;
  display: flex;
  flex-direction: column;
}
.warn-metric {
  background: var(--genie-warn-bg);
  color: var(--genie-warn-text);
}
.metric-num {
  font-size: 1.4rem;
  font-weight: 700;
}
.table-wrap {
  overflow-x: auto;
}
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
}
.data-table th,
.data-table td {
  border-bottom: 1px solid var(--genie-border);
  padding: 8px 10px;
  text-align: left;
  vertical-align: top;
}
.action-cell {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.small-btn {
  padding: 5px 9px;
  font-size: 0.82rem;
}
.chart-wrap {
  overflow-x: auto;
  margin-bottom: 14px;
}
.impact-svg {
  width: 100%;
  max-width: 760px;
  height: auto;
  display: block;
}
.status-ok {
  background: var(--genie-success-bg);
  color: var(--genie-success-text);
  border-radius: 8px;
  padding: 8px 12px;
  font-weight: 600;
}
.status-err {
  background: var(--genie-danger-bg);
  color: var(--genie-danger-text);
  border-radius: 8px;
  padding: 8px 12px;
  font-weight: 600;
}
.muted {
  color: var(--genie-text-muted);
}
.small-note {
  font-size: 0.85rem;
}
.ok-text {
  color: var(--genie-success-text);
  font-weight: 600;
}
@media (max-width: 860px) {
  .tab-grid,
  .split-diff,
  .form-grid,
  .spatial-form {
    grid-template-columns: 1fr;
  }
}
</style>
