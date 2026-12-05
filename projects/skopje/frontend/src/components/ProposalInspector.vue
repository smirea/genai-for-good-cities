<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon, ProgressRing } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { chatIndexLabel, decide, fieldLabel, flagLabel, fmt, municipalityName, rematchSelected, state, statusLabel, t, ui } from "../store.ts";
import type { FieldProvenance, Proposal } from "../types.ts";
import { fill } from "../ui-copy.ts";
import ErrorCallout from "./ErrorCallout.vue";
import RedactedText from "./RedactedText.vue";
import SplitDiff from "./SplitDiff.vue";

const props = defineProps<{ proposal: Proposal }>();
const emit = defineEmits<{ back: [] }>();

const p = computed(() => props.proposal);
const munLabel = computed(() => {
  const candidates = [...new Set(p.value.candidate_parcels.map((c) => c.municipality_id))];
  if (!p.value.cadastral_municipality_ko && candidates.length > 1) {
    return fill(ui.value.ambiguousMun, { names: candidates.map((id) => municipalityName(id)).join(" / ") });
  }
  const name = p.value.municipality_name;
  if (!p.value.municipality_id) return name || "—";
  return municipalityName(p.value.municipality_id, {
    municipality_name_en: name,
    municipality_name_mk: name,
    municipality_name_sq: name,
  });
});
const pending = computed(() => p.value.status === "pending_review");
const flags = computed(() => p.value.uncertainty_flags);
const hasOcrFlag = computed(() => flags.value.includes("low_confidence_ocr"));
const hasPiiFlag = computed(() => flags.value.includes("pii_manual_review_required"));
const confidence = computed(() => Math.round(p.value.base_confidence * 100));
const statusTone = computed(() => (p.value.status === "approved" ? "ok" : p.value.status === "rejected" ? "danger" : "warn"));

const roleHint = computed(() => {
  if (state.role === "gis_planner") return ui.value.plannerReadOnly;
  if (state.role === "cadastre_reviewer") return ui.value.reviewerNotApprover;
  return "";
});

function provValue(f: FieldProvenance): string {
  const v = f.value;
  if (v === null || v === undefined) return "—";
  if (typeof v !== "object") return String(v);
  const o = v as Record<string, unknown>;
  if ("count" in o) return `${o.count} × ${o.species_canonical ?? ""}`.trim();
  if ("required_trees" in o) return `${o.required_trees} × ${o.species_canonical ?? ""}`.trim();
  return JSON.stringify(v);
}
</script>

<template>
  <article class="g-sheet insp">
    <header class="insp-head">
      <button type="button" class="g-btn g-btn--ghost g-btn--sm g-only-sm back" @click="emit('back')">
        <GIcon name="chevron-left" :size="14" />{{ ui.backToQueue }}
      </button>
      <div class="insp-title-row">
        <div class="insp-title-text">
          <div class="insp-kicker">
            <span class="insp-status" :class="`is-${statusTone}`"><span class="dot" />{{ statusLabel(p.status) }}</span>
            <code>{{ p.proposal_id }}</code>
          </div>
          <h2 class="insp-title g-mono">{{ p.permit_no }}</h2>
          <p class="insp-sub">{{ p.issuing_authority }} · {{ t.cadastreVersionLabel }} v{{ p.cadastre_version }}</p>
        </div>
        <ProgressRing :value="confidence" :size="56" :stroke="5" :tone="confidence >= 75 ? 'ok' : 'warn'" :label="`${ui.confidence} ${confidence}%`">
          <span class="conf-val">{{ confidence }}<small>%</small></span>
        </ProgressRing>
      </div>
      <div class="insp-tags">
        <span v-if="p.redaction_log.length" class="g-tag g-tag--ok" :title="p.redaction_log.map((r) => fieldLabel(r.field)).join(', ')">
          <GIcon name="shield-check" :size="12" />{{ fill(ui.piiBadge, { n: p.redaction_log.length }) }}
        </span>
        <span class="g-tag g-tag--outline"><GIcon name="file" :size="12" />{{ ui.method }} · {{ p.extraction_method }}</span>
        <span
          v-if="p.chat_index_status && p.chat_index_status !== 'not_applicable'"
          class="g-tag"
          :class="p.chat_index_status === 'indexed' ? 'g-tag--info' : p.chat_index_status === 'pending_retry' ? 'g-tag--danger' : ''"
        >
          <GIcon name="chat" :size="12" />{{ t.review.chatIndexLabel }} · {{ chatIndexLabel(p.chat_index_status) }}
        </span>
        <span v-if="p.committed_cadastre_version" class="g-tag g-tag--accent">
          <GIcon name="check" :size="12" />{{ fill(ui.committedAs, { v: p.committed_cadastre_version }) }}
        </span>
      </div>
      <dl class="insp-kv">
        <div>
          <dt>{{ ui.parcel }}</dt>
          <dd>{{ p.cadastral_municipality_ko || t.review.missingKo }} · KP {{ p.parcel_kp || "?" }}</dd>
        </div>
        <div>
          <dt>{{ ui.municipality }}</dt>
          <dd :class="{ 'is-ambiguous': !p.cadastral_municipality_ko && p.candidate_parcels.length > 1 }">{{ munLabel }}</dd>
        </div>
        <div v-if="p.crs_info">
          <dt>CRS</dt>
          <dd class="g-mono">
            {{ p.crs_info.source_crs }} → {{ p.crs_info.target_crs }}
            <span v-if="p.crs_info.uncertainty_m !== null" class="nowrap">· ±{{ fmt(p.crs_info.uncertainty_m, 1) }}&nbsp;m</span>
          </dd>
        </div>
      </dl>
    </header>

    <div class="insp-body">
      <div v-if="flags.length" class="g-callout g-callout--warn">
        <span class="g-callout-icon"><GIcon name="shield-alert" :size="16" /></span>
        <div class="g-callout-body">
          <div class="g-callout-title">{{ ui.flagsTitle }} · {{ flags.length }}</div>
          <div class="flag-chips">
            <span v-for="f in flags" :key="f" class="g-tag g-tag--danger g-tag--wrap"><GIcon name="alert" :size="11" />{{ flagLabel(f) }}</span>
          </div>
          <ul v-if="p.uncertainty_reasons.length" class="reasons">
            <li v-for="r in p.uncertainty_reasons" :key="r">{{ r }}</li>
          </ul>
        </div>
      </div>
      <div v-else-if="pending" class="g-callout g-callout--ok">
        <span class="g-callout-icon"><GIcon name="shield-check" :size="16" /></span>
        <div class="g-callout-body">{{ ui.noFlags }}</div>
      </div>

      <div v-if="p.candidate_parcels.length > 1" class="cands">
        <div class="sec-title"><GIcon name="target" :size="14" />{{ ui.candidatesTitle }}</div>
        <p class="sec-hint">{{ ui.candidatesHint }}</p>
        <div class="cand-list">
          <button
            v-for="c in p.candidate_parcels"
            :key="c.parcel_id"
            type="button"
            class="cand"
            :aria-pressed="state.editor.ko === c.ko_display"
            :disabled="!pending"
            @click="state.editor.ko = c.ko_display"
          >
            <span class="cand-ko">{{ c.ko_display }}</span>
            <span class="cand-kp g-mono">KP {{ c.kp }}</span>
            <span class="cand-addr">{{ c.street_address }}</span>
          </button>
        </div>
      </div>

      <SplitDiff :proposal="p" />

      <div class="src-grid">
        <section class="src">
          <div class="sec-title"><GIcon name="file" :size="14" />{{ ui.sourceTitle }}</div>
          <div v-for="u in p.source_units" :key="u.locator" class="src-unit">
            <code class="src-loc">{{ u.locator }}</code>
            <p class="src-text"><RedactedText :text="u.text" /></p>
          </div>
          <p v-if="p.crs_info" class="src-crs g-mono">{{ p.crs_info.crs_pipeline }}</p>
        </section>

        <section v-if="p.field_provenance?.length" class="prov">
          <div class="sec-title"><GIcon name="search" :size="14" />{{ ui.provenanceTitle }}</div>
          <ul class="prov-list">
            <li v-for="f in p.field_provenance" :key="f.field" class="prov-item">
              <div class="prov-top">
                <span class="prov-field" :title="f.field">{{ fieldLabel(f.field) }}</span>
                <span v-if="f.needs_manual_verification" class="g-tag g-tag--warn">{{ ui.needsCheck }}</span>
              </div>
              <div class="prov-val">{{ provValue(f) }}</div>
              <div class="prov-meta">
                <span class="prov-bar"><span :style="{ width: `${Math.round(f.confidence * 100)}%` }" :class="{ low: f.confidence < 0.75 }" /></span>
                <span class="g-mono">{{ Math.round(f.confidence * 100) }}% · {{ f.source_locator }}</span>
              </div>
            </li>
          </ul>
        </section>
      </div>
    </div>

    <footer v-if="pending" class="decision">
      <div class="decision-head">
        <h3 class="sec-title sec-title--lg"><GIcon name="check" :size="15" />{{ ui.decisionTitle }}</h3>
        <code class="decision-ver">{{ fill(ui.decisionSub, { v: state.cadastreVersion }) }}</code>
      </div>

      <div class="decision-grid">
        <label class="g-field">
          <span class="g-label">{{ t.review.editKoLabel }}</span>
          <input v-model="state.editor.ko" class="g-input" placeholder="КО Карпош 1" autocomplete="off" />
        </label>
        <label class="g-field">
          <span class="g-label">{{ t.review.reviewerNoteLabel }}</span>
          <input v-model="state.editor.note" class="g-input" autocomplete="off" />
        </label>
      </div>

      <label v-if="hasOcrFlag" class="check-row">
        <input v-model="state.editor.verifyOcr" type="checkbox" class="g-switch" />
        <span>{{ t.review.verifyOcrLabel }}</span>
      </label>

      <template v-if="hasPiiFlag">
        <label class="g-field">
          <span class="g-label">{{ t.review.editRedactedTextLabel }}</span>
          <textarea v-model="state.editor.redactedText" class="g-textarea g-input--mono" rows="3" />
        </label>
        <label class="check-row">
          <input v-model="state.editor.verifyPii" type="checkbox" class="g-switch" />
          <span>{{ t.review.verifyPiiLabel }}</span>
        </label>
      </template>

      <p v-if="roleHint" class="role-hint"><GIcon name="info" :size="13" />{{ roleHint }}</p>

      <ErrorCallout v-if="state.editor.error" :error="state.editor.error">
        <button v-if="state.editor.error.status === 409" type="button" class="g-btn g-btn--sm err-btn" :disabled="state.editor.busy !== null" @click="rematchSelected">
          <span v-if="state.editor.busy" class="g-spin" /><GIcon v-else name="refresh" :size="13" />{{ ui.rematch }}
        </button>
      </ErrorCallout>

      <div class="actions">
        <button type="button" class="g-btn" :disabled="state.editor.busy !== null" @click="decide('edit')">
          <span v-if="state.editor.busy === 'edit'" class="g-spin" /><GIcon v-else name="refresh" :size="14" />{{ t.review.saveEditBtn }}
        </button>
        <span class="actions-spacer" />
        <button type="button" class="g-btn g-btn--danger" :disabled="state.editor.busy !== null" @click="decide('reject')">
          <span v-if="state.editor.busy === 'reject'" class="g-spin" /><GIcon v-else name="x" :size="14" />{{ t.review.rejectBtn }}
        </button>
        <button type="button" class="g-btn g-btn--primary" :disabled="state.editor.busy !== null" @click="decide('approve')">
          <span v-if="state.editor.busy === 'approve'" class="g-spin" /><GIcon v-else name="shield-check" :size="14" />{{ t.review.approveBtn }}
        </button>
      </div>
    </footer>
    <footer v-else class="decision decision--closed">
      <div class="g-callout" :class="p.status === 'approved' ? 'g-callout--ok' : 'g-callout--plain'">
        <span class="g-callout-icon"><GIcon :name="p.status === 'approved' ? 'check' : 'x'" :size="16" /></span>
        <div class="g-callout-body">
          <div class="g-callout-title">{{ ui.closedTitle }} · {{ statusLabel(p.status) }}</div>
          {{ ui.closedBody }}
          <span v-if="p.reviewer_note" class="closed-note">“{{ p.reviewer_note }}”</span>
        </div>
      </div>
    </footer>
  </article>
</template>

<style scoped>
.insp {
  overflow: hidden;
}

.insp-head {
  padding: 16px 18px 14px;
  border-bottom: 1px solid var(--g-line);
  background:
    radial-gradient(120% 100% at 100% 0%, var(--g-accent-soft), transparent 60%),
    var(--g-sheet);
}

.back {
  margin: -4px 0 8px -6px;
}

.insp-title-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.insp-title-text {
  min-width: 0;
}

.insp-kicker {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.insp-status {
  --tone: var(--g-warn);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 9px 2px 7px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--tone) 10%, transparent);
  color: var(--tone);
  font-weight: 650;
}

.insp-status.is-ok {
  --tone: var(--g-ok);
}

.insp-status.is-danger {
  --tone: var(--g-danger);
}

.insp-status .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.insp-title {
  margin-top: 6px;
  font-size: 21px;
  font-weight: 680;
  letter-spacing: -0.01em;
  color: var(--g-ink);
  overflow-wrap: anywhere;
}

.insp-sub {
  margin-top: 2px;
  font-size: 12.5px;
  color: var(--g-ink-3);
}

.conf-val {
  font-size: 14px;
  font-weight: 700;
  color: var(--g-ink);
}

.conf-val small {
  font-size: 9px;
  color: var(--g-ink-3);
}

.insp-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.insp-kv {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 8px 16px;
  margin: 12px 0 0;
}

.insp-kv dt {
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.insp-kv dd {
  margin: 2px 0 0;
  font-size: 13px;
  font-weight: 560;
  color: var(--g-ink);
  overflow-wrap: anywhere;
}

.insp-kv dd.g-mono {
  font-size: 11.5px;
}

.insp-kv dd.is-ambiguous {
  color: var(--g-warn);
}

.nowrap {
  white-space: nowrap;
}

.insp-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 16px 18px;
}

.flag-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 6px;
}

.reasons {
  margin: 8px 0 0;
  padding-left: 18px;
  font-size: 12.5px;
  line-height: 1.5;
}

.sec-title {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--g-ink-2);
}

.sec-title--lg {
  font-size: 14px;
  letter-spacing: 0;
  text-transform: none;
  color: var(--g-ink);
}

.sec-hint {
  margin-top: 3px;
  font-size: 12.5px;
  color: var(--g-ink-3);
}

.cand-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 8px;
  margin-top: 9px;
}

.cand {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border: 1px solid var(--g-line-2);
  border-radius: 10px;
  background: var(--g-sheet);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.12s,
    background 0.12s;
}

.cand:hover:not(:disabled) {
  border-color: var(--g-line-3);
  background: var(--g-inset);
}

.cand[aria-pressed="true"] {
  border-color: var(--g-accent);
  background: var(--g-accent-soft);
  box-shadow: 0 0 0 3px var(--g-accent-soft);
}

.cand:disabled {
  cursor: default;
  opacity: 0.7;
}

.cand-ko {
  font-size: 13px;
  font-weight: 650;
  color: var(--g-ink);
}

.cand-kp {
  font-size: 11.5px;
  color: var(--g-accent-ink);
}

.cand-addr {
  font-size: 11.5px;
  line-height: 1.4;
  color: var(--g-ink-3);
}

.src-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  gap: 16px;
}

.src-unit {
  display: flex;
  gap: 10px;
  margin-top: 9px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--g-inset);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.src-loc {
  flex: none;
  height: fit-content;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--g-sheet);
  font-size: 10.5px;
  color: var(--g-accent-ink);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.src-text {
  min-width: 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--g-ink);
  overflow-wrap: anywhere;
}

.src-crs {
  margin-top: 6px;
  font-size: 11px;
  color: var(--g-ink-3);
}

.prov-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 9px 0 0;
  padding: 0;
  list-style: none;
}

.prov-item {
  padding: 8px 0;
  border-bottom: 1px solid var(--g-line);
}

.prov-item:last-child {
  border-bottom: 0;
}

.prov-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.prov-field {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--g-ink-3);
}

.prov-val {
  margin-top: 2px;
  font-size: 13px;
  font-weight: 600;
  color: var(--g-ink);
  overflow-wrap: anywhere;
}

.prov-meta {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 4px;
  font-size: 10.5px;
  color: var(--g-ink-3);
}

.prov-bar {
  flex: none;
  width: 54px;
  height: 4px;
  border-radius: 4px;
  background: var(--g-inset-2);
  overflow: hidden;
}

.prov-bar span {
  display: block;
  height: 100%;
  background: var(--g-ok);
}

.prov-bar span.low {
  background: var(--g-warn);
}

.decision {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 18px 18px;
  border-top: 1px solid var(--g-line);
  background: var(--g-inset);
}

.decision--closed {
  background: var(--g-sheet);
}

.decision-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.decision-ver {
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--g-sheet);
  font-size: 11px;
  color: var(--g-ink-3);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.decision-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 12px;
}

.check-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 13px;
  line-height: 1.45;
  color: var(--g-ink);
  cursor: pointer;
}

.check-row .g-switch {
  flex: none;
  margin-top: 1px;
}

.role-hint {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--g-ink-3);
}

.role-hint :deep(.g-icon) {
  flex: none;
  margin-top: 2px;
}

.err-btn {
  margin-top: 8px;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.actions-spacer {
  flex: 1;
}

.closed-note {
  display: block;
  margin-top: 4px;
  font-style: italic;
}

@media (max-width: 1100px) {
  .src-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .decision-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .actions .g-btn {
    flex: 1 1 auto;
  }

  .actions-spacer {
    display: none;
  }
}
</style>
