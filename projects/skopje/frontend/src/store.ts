// SPDX-License-Identifier: Apache-2.0
import { createToaster, errorText, formatNumber, GenieBffClient, HttpError } from "@genai-cities/genie-ui";
import { computed, markRaw, reactive, watch } from "vue";
import { round } from "./geo.ts";
import { SKOPJE_LOCALES, type SkopjeLang } from "./locales.ts";
import type {
  Actor,
  AuditEntry,
  CadastreFeature,
  DecisionAction,
  DecisionError,
  ImpactPayload,
  MunicipalityRow,
  Obligation,
  ObligationFilter,
  Proposal,
  SampleKind,
  SpatialResult,
  StaffRole,
  ViewId,
} from "./types.ts";
import { fill, UI_COPY } from "./ui-copy.ts";

const API = "/api/domain/skopje";

export const client = new GenieBffClient("");
export const toaster = createToaster();

export const RADIUS_STEPS = [300, 600, 1200, 2500];

export const PRESETS = [
  { id: "karpos", lon: 21.4092, lat: 42.0021, kp: "1234/1", label: { en: "Karpoš 1", mk: "Карпош 1", sq: "Karposh 1" } },
  { id: "centar", lon: 21.4318, lat: 41.9968, kp: "1234/1", label: { en: "Centar 1", mk: "Центар 1", sq: "Qendër 1" } },
  { id: "cair", lon: 21.4414, lat: 42.0157, kp: "510/2", label: { en: "Čair 1", mk: "Чаир 1", sq: "Çair 1" } },
  { id: "aerodrom", lon: 21.4664, lat: 41.986, kp: "882/3", label: { en: "Aerodrom", mk: "Аеродром", sq: "Aerodrom" } },
] as const;

export const LAYERS = {
  cadastre: { path: `${API}/cadastre/export.geojson`, prefix: "skopje-green-cadastre" },
  obligations: { path: `${API}/obligations/export.geojson`, prefix: "skopje-obligations" },
  priority: { path: `${API}/analytics/priority-greening.geojson`, prefix: "skopje-priority-greening" },
} as const;

export type LayerId = keyof typeof LAYERS;

const SAMPLES: Record<SampleKind, { permitNo: string; text: string; method: string; ocr: number | null }> = {
  ambiguous: {
    permitNo: "SKP-2026-AMB-1234",
    method: "",
    ocr: null,
    text: "Одобрение за сеча на 2 дрвја липа (обем на стебло 94.25 cm) на КП 1234/1. Задолжително заменско садење: 6 дрвја до 2027-06-30. Инвеститор: Марко Петровски, ЕМБГ 1204985450012.",
  },
  albanian: {
    permitNo: "SKP-2026-SQ-510",
    method: "",
    ocr: null,
    text: "Leje për prerje të 1 pemëve rrapi (perimetri 125.66 cm) në KK Çair 1, PK 510/2. Mbjellje kompensuese e detyrueshme: 4 pemë deri 2027-09-15. Investitor: Arben Krasniqi.",
  },
  ocr: {
    permitNo: "SKP-2026-OCR-882",
    method: "ocr",
    ocr: 0.54,
    text: "Одобрение за сеча на 1 дрво липа на КО Аеродром, КП 882/3. Заменско садење: 3 дрвја до 2027-10-01.",
  },
};

const DXF_SAMPLE = [
  "0", "SECTION", "2", "HEADER", "0", "ENDSEC",
  "0", "SECTION", "2", "ENTITIES",
  "0", "TEXT", "8", "TREES", "10", "21.4664", "20", "41.9860", "40", "1.0",
  "1", "KO Aerodrom KP 882/3 removal 1 tree Tilia compensatory planting 3 trees due 2027-11-30",
  "0", "ENDSEC", "0", "EOF",
].join("\n");

export const state = reactive({
  locale: "en" as SkopjeLang,
  view: "review" as ViewId,
  role: "cadastre_approver" as StaffRole,
  actor: null as Actor | null,
  authBusy: false,
  authError: "",
  cadastreVersion: 1,
  refreshing: false,
  proposals: [] as Proposal[],
  selectedId: null as string | null,
  obligations: [] as Obligation[],
  impact: null as ImpactPayload | null,
  features: [] as CadastreFeature[],
  audit: [] as AuditEntry[],
  intake: {
    permitNo: "",
    authority: "City of Skopje",
    text: "",
    method: "",
    ocr: null as number | null,
    file: null as File | null,
    busy: false,
    sample: null as SampleKind | "dxf" | "dwg" | null,
    error: null as DecisionError | null,
  },
  editor: {
    ko: "",
    redactedText: "",
    verifyOcr: false,
    verifyPii: false,
    note: "",
    busy: null as DecisionAction | null,
    error: null as DecisionError | null,
    done: null as DecisionAction | null,
  },
  spatial: {
    lon: PRESETS[0].lon as number,
    lat: PRESETS[0].lat as number,
    radius: 300,
    result: null as SpatialResult | null,
    busy: false,
    heat: false,
    zoom: "site" as "site" | "city",
  },
  oblFilter: "all" as ObligationFilter,
  verifyCounts: {} as Record<string, number>,
  verifyNotes: {} as Record<string, string>,
  oblBusy: null as string | null,
  impactSelected: null as string | null,
  auditOpen: false,
  outboxBusy: false,
});

let chatSender: ((text: string) => Promise<void> | void) | null = null;

export function registerChatSender(fn: typeof chatSender) {
  chatSender = fn;
}

export const t = computed(() => SKOPJE_LOCALES[state.locale]);
export const ui = computed(() => UI_COPY[state.locale]);

const NUMBER_LOCALES: Record<SkopjeLang, string> = { en: "en-GB", mk: "mk-MK", sq: "sq-AL" };
export const numberLocale = computed(() => NUMBER_LOCALES[state.locale]);

export function fmt(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return formatNumber(value, numberLocale.value, digits);
}

// Chromium builds with trimmed ICU data (Electron shells, some kiosks) lack mk/sq and silently fall back to en-US.
const SHORT_MONTHS: Partial<Record<SkopjeLang, string[]>> = {
  mk: ["јан", "фев", "мар", "апр", "мај", "јун", "јул", "авг", "сеп", "окт", "ное", "дек"],
  sq: ["jan", "shk", "mar", "pri", "maj", "qer", "korr", "gush", "sht", "tet", "nën", "dhj"],
};
const dateLocaleSupported = computed(() => Intl.DateTimeFormat.supportedLocalesOf(numberLocale.value).length > 0);

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  if (Number.isNaN(d.getTime())) return iso;
  const months = SHORT_MONTHS[state.locale];
  if (!dateLocaleSupported.value && months) return `${d.getDate()} ${months[d.getMonth()]} ${d.getFullYear()}`;
  return new Intl.DateTimeFormat(numberLocale.value, { dateStyle: "medium" }).format(d);
}

export function fmtTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const locale = dateLocaleSupported.value ? numberLocale.value : "en-GB";
  return new Intl.DateTimeFormat(locale, { dateStyle: "short", timeStyle: "medium" }).format(d);
}

export function daysUntil(iso: string | null): number | null {
  if (!iso) return null;
  const due = new Date(`${iso}T00:00:00`).getTime();
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.round((due - today.getTime()) / 86_400_000);
}

export const selectedProposal = computed(
  () => state.proposals.find((p) => p.proposal_id === state.selectedId) ?? null,
);

export const pendingCount = computed(() => state.proposals.filter((p) => p.status === "pending_review").length);

export const treeFeatures = computed(() => state.features.filter((f) => f.properties.record_kind === "official_cadastre_tree"));
export const zoneFeatures = computed(() =>
  state.features.filter((f) => f.properties.record_kind === "official_cadastre_green_zone"),
);
export const activeTreeCount = computed(() => treeFeatures.value.filter((f) => f.properties.status === "active").length);

export function effectiveStatus(o: Obligation): string {
  return o.effective_status ?? o.status;
}

export function unfulfilled(o: Obligation): number {
  return o.unfulfilled_trees ?? Math.max(0, o.required_trees - o.verified_trees);
}

export const obligationStats = computed(() => {
  const by = (s: string) => state.obligations.filter((o) => effectiveStatus(o) === s).length;
  return {
    planned: by("planned"),
    executed: state.obligations.filter((o) => o.status === "executed").length,
    verified: state.obligations.filter((o) => o.status === "verified").length,
    overdue: by("overdue"),
    excludedTrees: state.obligations.reduce((acc, o) => acc + unfulfilled(o), 0),
  };
});

export const filteredObligations = computed(() => {
  const f = state.oblFilter;
  const list = f === "all" ? state.obligations : state.obligations.filter((o) => effectiveStatus(o) === f || o.status === f);
  const rank: Record<string, number> = { overdue: 0, planned: 1, executed: 2, verified: 3 };
  return [...list].sort((a, b) => (rank[effectiveStatus(a)] ?? 9) - (rank[effectiveStatus(b)] ?? 9));
});

export const hasPendingOutbox = computed(
  () =>
    state.proposals.some((p) => p.chat_index_status === "pending_retry") ||
    state.obligations.some((o) => o.chat_index_status === "pending_retry"),
);

export const municipalities = computed(() =>
  [...(state.impact?.municipalities ?? [])].sort((a, b) => b.priority_score - a.priority_score),
);

export const selectedMunicipality = computed(
  () => municipalities.value.find((m) => m.municipality_id === state.impactSelected) ?? municipalities.value[0] ?? null,
);

export function munName(m: Pick<MunicipalityRow, "name_mk" | "name_sq" | "name_en" | "name_mk_latn">): string {
  if (state.locale === "mk") return m.name_mk;
  if (state.locale === "sq") return m.name_sq;
  return m.name_mk_latn || m.name_en;
}

export function municipalityName(id: string, fallback: Partial<Obligation> = {}): string {
  const row = state.impact?.municipalities.find((m) => m.municipality_id === id);
  if (row) return munName(row);
  if (state.locale === "mk") return fallback.municipality_name_mk ?? id;
  if (state.locale === "sq") return fallback.municipality_name_sq ?? id;
  return fallback.municipality_name_en ?? id;
}

function humanize(key: string): string {
  const text = key.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function flagLabel(flag: string): string {
  return ui.value.flagLabels[flag] ?? humanize(flag);
}

export function fieldLabel(field: string): string {
  return ui.value.fieldLabels[field] ?? humanize(field);
}

export function zoneTypeLabel(type: string): string {
  return ui.value.zoneTypes[type] ?? humanize(type);
}

export function auditActionLabel(action: string): string {
  return ui.value.auditActions[action] ?? humanize(action);
}

export function auditDetailLabel(key: string): string {
  return ui.value.auditDetailKeys[key] ?? humanize(key);
}

export function roleName(role: string): string {
  return ui.value.roleNames[role] ?? role;
}

export function shortStatus(status: string): string {
  if (status === "executed") return ui.value.oblExecutedShort;
  if (status === "verified") return ui.value.oblVerifiedShort;
  return statusLabel(status);
}

export const actorName = computed(() => {
  if (!state.actor) return ui.value.signedOut;
  return state.actor.dev ? ui.value.staffNames[state.role] : state.actor.name;
});

export function statusLabel(status: string): string {
  const own = ui.value.statusLabels[status];
  if (own) return own;
  const obl: Record<string, string> = {
    planned: t.value.obligations.planned,
    executed: t.value.obligations.executed,
    verified: t.value.obligations.verified,
    overdue: t.value.obligations.overdue,
  };
  return obl[status] ?? status;
}

export function chatIndexLabel(status?: string): string {
  const key = status ?? "not_applicable";
  return t.value.review.chatIndexStatuses[key] ?? key;
}

export function parseError(err: unknown): DecisionError {
  if (err instanceof HttpError) {
    try {
      const parsed = JSON.parse(err.body) as { detail?: unknown };
      const d = parsed.detail;
      if (d && typeof d === "object") {
        const obj = d as { code?: string; message?: string };
        return { status: err.status, code: obj.code ?? null, message: obj.message ?? JSON.stringify(d) };
      }
      if (typeof d === "string") {
        const m = /^([A-Z][A-Z0-9_]{3,}):\s*(.*)$/s.exec(d);
        return { status: err.status, code: m?.[1] ?? null, message: m?.[2] ?? d };
      }
    } catch {
      // non-JSON error body: fall back to the raw text below
    }
    return { status: err.status, code: null, message: err.body || err.message };
  }
  return { status: null, code: null, message: err instanceof Error ? err.message : String(err) };
}

function syncEditor(p: Proposal) {
  state.selectedId = p.proposal_id;
  state.editor.ko = p.cadastral_municipality_ko ?? "";
  state.editor.redactedText = p.redacted_text ?? "";
  state.editor.verifyOcr = !p.uncertainty_flags.includes("low_confidence_ocr");
  state.editor.verifyPii = !p.uncertainty_flags.includes("pii_manual_review_required");
  state.editor.note = p.reviewer_note ?? "";
}

export function selectProposal(p: Proposal) {
  if (state.selectedId !== p.proposal_id) {
    state.editor.error = null;
    state.editor.done = null;
  }
  syncEditor(p);
}

export async function refreshAll() {
  if (!state.actor) return;
  state.refreshing = true;
  try {
    const [props, obls, impact, geo, audit] = await Promise.all([
      client.getJson<{ cadastre_version: number; proposals: Proposal[] }>(`${API}/proposals`),
      client.getJson<{ obligations: Obligation[] }>(`${API}/obligations`),
      client.getJson<ImpactPayload>(`${API}/analytics/cumulative-impact`),
      client.getJson<{ features: CadastreFeature[] }>(`${API}/cadastre/export.geojson`),
      client.getJson<{ entries: AuditEntry[] }>(`${API}/audit?limit=60`),
    ]);
    state.cadastreVersion = props.cadastre_version;
    state.proposals = props.proposals;
    state.obligations = obls.obligations;
    for (const o of obls.obligations) {
      const count = state.verifyCounts[o.obligation_id];
      // The verified count is cumulative: anything at or below what is already verified would revert trees.
      if (count === undefined || count <= o.verified_trees || count > o.required_trees) {
        state.verifyCounts[o.obligation_id] = o.required_trees;
      }
    }
    state.impact = impact;
    state.features = geo.features;
    state.audit = audit.entries;
    if (state.spatial.result) void runSpatial();
    const current = selectedProposal.value ?? state.proposals.find((p) => p.status === "pending_review") ?? state.proposals[0];
    if (current) syncEditor(current);
  } catch (err) {
    toaster.push(errorText(err), "error");
  } finally {
    state.refreshing = false;
  }
}

export async function signInAs(role: StaffRole) {
  state.authBusy = true;
  state.authError = "";
  try {
    const name = ui.value.staffNames[role];
    const res = await client.mintDevToken(role, name);
    state.role = role;
    state.actor = { name: res.name || name, roles: res.roles, dev: true };
    state.editor.error = null;
    await refreshAll();
    toaster.push(fill(ui.value.toastSignedIn, { name: state.actor.name }), "info");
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
    state.role = ctx.roles.includes("cadastre_approver")
      ? "cadastre_approver"
      : ctx.roles.includes("cadastre_reviewer")
        ? "cadastre_reviewer"
        : "gis_planner";
    state.actor = { name: ctx.name, roles: ctx.roles };
    await refreshAll();
    toaster.push(fill(ui.value.toastSignedIn, { name: ctx.name }), "info");
    return true;
  } catch (err) {
    state.authError = errorText(err);
    return false;
  } finally {
    state.authBusy = false;
  }
}

export function loadSample(kind: SampleKind) {
  const s = SAMPLES[kind];
  state.intake.file = null;
  state.intake.error = null;
  state.intake.sample = kind;
  state.intake.permitNo = s.permitNo;
  state.intake.authority = "City of Skopje";
  state.intake.text = s.text;
  state.intake.method = s.method;
  state.intake.ocr = s.ocr;
}

export function setFile(file: File | null) {
  state.intake.file = file ? markRaw(file) : null;
  state.intake.error = null;
  if (file) state.intake.sample = null;
}

async function matchExtraction(extractionId: string) {
  const matched = await client.postJson<Proposal>(`${API}/extractions/${encodeURIComponent(extractionId)}/match`, {});
  await refreshAll();
  selectProposal(matched);
  toaster.push(fill(ui.value.matched, { permit: matched.permit_no, id: matched.proposal_id }), "ok");
}

export async function rematchSelected() {
  const p = selectedProposal.value;
  if (!p) return;
  state.editor.busy = "edit";
  state.editor.error = null;
  try {
    await matchExtraction(p.extraction_id);
  } catch (err) {
    state.editor.error = parseError(err);
  } finally {
    state.editor.busy = null;
  }
}

export async function extractAndMatch() {
  const { intake } = state;
  intake.busy = true;
  intake.error = null;
  try {
    let ext: { extraction_id: string };
    if (intake.file) {
      const form = new FormData();
      form.append("file", intake.file);
      if (intake.permitNo.trim()) form.append("permit_no", intake.permitNo.trim());
      if (intake.authority.trim()) form.append("issuing_authority", intake.authority.trim());
      form.append("language", state.locale);
      ext = await client.postForm(`${API}/documents/extract`, form);
    } else {
      const payload: Record<string, unknown> = {
        permit_no: intake.permitNo.trim() || undefined,
        issuing_authority: intake.authority.trim() || "City of Skopje",
        language: state.locale,
        text: intake.text,
      };
      if (intake.method) payload.extraction_method_override = intake.method;
      if (intake.ocr !== null) payload.ocr_confidence_override = intake.ocr;
      ext = await client.postJson(`${API}/documents/extract`, payload);
    }
    await matchExtraction(ext.extraction_id);
  } catch (err) {
    intake.error = parseError(err);
  } finally {
    intake.busy = false;
  }
}

export async function runCadSample(kind: "dxf" | "dwg") {
  const { intake } = state;
  intake.busy = true;
  intake.error = null;
  intake.sample = kind;
  try {
    const form = new FormData();
    if (kind === "dwg") {
      form.append("file", new File([new Uint8Array([65, 67, 49, 48, 51, 50])], "site_plan_proprietary.dwg", { type: "application/acad" }));
    } else {
      form.append("file", new File([DXF_SAMPLE], "aerodrom_site_plan.dxf", { type: "application/dxf" }));
      form.append("permit_no", "SKP-2026-DXF-DEMO");
      form.append("issuing_authority", "City of Skopje");
      form.append("language", state.locale);
    }
    const ext = await client.postForm<{ extraction_id: string }>(`${API}/documents/extract`, form);
    await matchExtraction(ext.extraction_id);
  } catch (err) {
    intake.error = parseError(err);
  } finally {
    intake.busy = false;
  }
}

export async function decide(action: DecisionAction) {
  const p = selectedProposal.value;
  if (!p) return;
  const { editor } = state;
  editor.busy = action;
  editor.error = null;
  editor.done = null;
  try {
    const edits: Record<string, unknown> = {};
    if (action === "edit") {
      if (editor.ko.trim()) edits.cadastral_municipality_ko = editor.ko.trim();
      if (editor.verifyOcr) edits.verify_low_confidence_ocr = true;
      if (p.uncertainty_flags.includes("pii_manual_review_required")) {
        if (editor.redactedText.trim() && editor.redactedText !== p.redacted_text) edits.redacted_text = editor.redactedText;
        if (editor.verifyPii) edits.verify_pii_redacted = true;
      }
    }
    const updated = await client.postJson<Proposal>(`${API}/proposals/${encodeURIComponent(p.proposal_id)}/decision`, {
      action,
      expected_cadastre_version: state.cadastreVersion,
      edits,
      reviewer_note: editor.note || undefined,
    });
    await refreshAll();
    selectProposal(updated);
    editor.done = action;
    toaster.push(`${ui.value.decisionDone[action]} · ${updated.proposal_id}`, action === "reject" ? "info" : "ok");
  } catch (err) {
    editor.error = parseError(err);
  } finally {
    editor.busy = null;
  }
}

export async function downloadLayer(id: LayerId) {
  const layer = LAYERS[id];
  try {
    await client.download(layer.path, `${layer.prefix}-v${state.cadastreVersion}.geojson`);
    toaster.push(fill(ui.value.toastExported, { layer: ui.value.layers[id].title, v: state.cadastreVersion }), "ok");
  } catch (err) {
    toaster.push(errorText(err), "error");
  }
}

let spatialSeq = 0;

export async function runSpatial() {
  const seq = ++spatialSeq;
  state.spatial.busy = true;
  try {
    const { lon, lat, radius } = state.spatial;
    const res = await client.getJson<SpatialResult>(
      `${API}/spatial/near?lon=${encodeURIComponent(String(lon))}&lat=${encodeURIComponent(String(lat))}&r=${encodeURIComponent(String(radius))}`,
    );
    if (seq === spatialSeq) state.spatial.result = res;
  } catch (err) {
    if (seq === spatialSeq) toaster.push(errorText(err), "error");
  } finally {
    if (seq === spatialSeq) state.spatial.busy = false;
  }
}

export function setPoint(lon: number, lat: number, radius?: number) {
  state.spatial.lon = round(lon);
  state.spatial.lat = round(lat);
  if (radius !== undefined) state.spatial.radius = radius;
  void runSpatial();
}

export function sitePrompt(): string {
  const r = state.spatial.result;
  const { lon, lat } = state.spatial;
  const permits = r?.obligations.map((o) => o.permit_no).join(", ");
  return permits
    ? fill(ui.value.sitePromptWith, { permits, lon, lat })
    : fill(ui.value.sitePromptWithout, { lon, lat });
}

export async function askAboutSite() {
  if (!state.spatial.result || !chatSender) return;
  await chatSender(sitePrompt());
}

export async function advanceObligation(id: string, status: "executed" | "verified") {
  state.oblBusy = id;
  try {
    const payload: Record<string, unknown> = {
      status,
      note: (state.verifyNotes[id] ?? "").trim() || (status === "verified" ? ui.value.noteVerified : ui.value.notePlanted),
    };
    if (status === "verified" && state.verifyCounts[id] !== undefined) payload.verified_trees = state.verifyCounts[id];
    await client.postJson(`${API}/obligations/${encodeURIComponent(id)}/status`, payload);
    await refreshAll();
    toaster.push(fill(ui.value.toastObligation, { id, status: statusLabel(status) }), "ok");
  } catch (err) {
    toaster.push(errorText(err), "error");
  } finally {
    state.oblBusy = null;
  }
}

export async function reconcileOutbox() {
  state.outboxBusy = true;
  try {
    const res = await client.postJson<{ processed: number; failed: number; pending_remaining: number }>(
      `${API}/admin/reconcile-outbox`,
      {},
    );
    await refreshAll();
    toaster.push(
      fill(ui.value.reconciled, { processed: res.processed, total: res.processed + res.failed, pending: res.pending_remaining }),
      res.pending_remaining ? "info" : "ok",
    );
  } catch (err) {
    toaster.push(errorText(err), "error");
  } finally {
    state.outboxBusy = false;
  }
}

export function focusMunicipalityOnMap(m: MunicipalityRow) {
  if (!m.centroid) return;
  state.view = "spatial";
  setPoint(m.centroid.lon, m.centroid.lat, 1200);
}

export async function initStore() {
  watch(
    () => state.locale,
    (val) => {
      document.documentElement.lang = val;
    },
    { immediate: true },
  );
  await signInAs("cadastre_approver");
  await runSpatial();
}
