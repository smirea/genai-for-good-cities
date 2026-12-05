<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { EmptyState, GIcon, ThresholdMeter } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { underreportingCaveat } from "../content-i18n.ts";
import {
  docTitle,
  downloadFlagBrief,
  flagIcon,
  flagLocationLong,
  flagLocationShort,
  flagMetrics,
  flagRuleText,
  flagTone,
  isPlanner,
  loadProfile,
  loadRevisions,
  openEvidence,
  previewOnly,
  selectedFlag,
  state,
  stopShortName,
  submitDisposition,
  t,
  ui,
} from "../store.ts";

const flag = selectedFlag;
const draft = computed(() => (flag.value ? state.drafts[flag.value.flag_id] : undefined));
const metrics = computed(() => (flag.value ? flagMetrics(flag.value) : []));
const history = computed(() => {
  const f = flag.value;
  if (!f) return [];
  const list = f.disposition_history?.length ? f.disposition_history : f.disposition ? [f.disposition] : [];
  return [...list].sort((a, b) => b.audit_id - a.audit_id);
});
const revisions = computed(() => (flag.value ? state.revisions[flag.value.flag_id] : undefined));
const statusKeys = computed(() => Object.keys(t.value.flags.statuses));
const canRecord = computed(() => isPlanner.value && !previewOnly.value);
const nearestStop = computed(() => {
  const id = flag.value?.metrics.nearest_stop_id;
  if (typeof id !== "string") return null;
  for (const r of state.spatial?.routes ?? []) {
    const stop = r.stops.find((s) => s.stop_id === id);
    if (stop) return stopShortName(stop);
  }
  return typeof flag.value?.metrics.nearest_stop_name === "string" ? flag.value.metrics.nearest_stop_name : null;
});

function showOnMap() {
  const f = flag.value;
  if (!f) return;
  if (f.location_type === "route") void loadProfile(f.location_id);
  state.view = "corridors";
}

function fmtTime(iso: string): string {
  return iso.replace("T", " ").slice(0, 16);
}
</script>

<template>
  <section class="fi g-sheet" aria-live="polite">
    <EmptyState v-if="!flag" icon="flag" :title="ui.selectFlag" />
    <template v-else>
      <div class="fi-scroll">
      <header class="fi-head" :data-tone="flagTone(flag.flag_type)">
        <span class="fi-icon"><GIcon :name="flagIcon(flag.flag_type)" :size="18" /></span>
        <div class="fi-head-text">
          <div class="g-eyebrow">{{ t.flags.flagTypes[flag.flag_type] ?? flag.flag_type }}</div>
          <h2 class="fi-title">{{ flagLocationShort(flag) }}</h2>
          <p class="fi-loc">{{ flagLocationLong(flag) }}</p>
        </div>
        <button type="button" class="g-btn g-btn--sm g-btn--ghost fi-map" @click="showOnMap">
          <GIcon name="map" :size="14" /><span class="g-hide-sm">{{ ui.viewOnMap }}</span>
        </button>
      </header>

      <div class="fi-tags">
        <span class="g-tag g-tag--warn">{{ t.flags.preparatoryFlagBadge }}</span>
        <span class="g-tag">{{ ui.placeholderTag }}</span>
        <span v-if="flag.revision_id" class="g-tag g-tag--mono">{{ flag.revision_id }}</span>
        <span class="g-tag g-tag--mono">{{ ui.engine }} {{ flag.engine_version.replace(/^.*-(\d)/, "$1") }}</span>
      </div>

      <section class="fi-section">
        <h3 class="g-eyebrow fi-h">{{ ui.triggeredRule }}</h3>
        <blockquote class="fi-rule">{{ flagRuleText(flag) }}</blockquote>
      </section>

      <section class="fi-section">
        <h3 class="g-eyebrow fi-h">{{ ui.metricsTitle }}</h3>
        <div class="fi-meters">
          <ThresholdMeter
            v-for="m in metrics"
            :key="m.label"
            :label="m.label"
            :value="m.value"
            :threshold="m.threshold"
            :unit="m.unit"
            :direction="m.direction"
            :digits="m.digits"
            :trigger="m.trigger"
            :max="m.unit === '%' && m.direction === 'min' ? 100 : undefined"
            :threshold-label="ui.threshold"
            :null-label="ui.noData"
          />
        </div>
        <p v-if="flag.location_type === 'neighborhood' && nearestStop" class="g-hint fi-near">
          <GIcon name="pin" :size="13" />
          {{ ui.nearestStop }}: {{ nearestStop }} · {{ t.profiles.linePrefix }} {{ flag.metrics.nearest_route_id }}
        </p>
        <p class="g-hint">{{ underreportingCaveat(state.locale, flag.underreporting_caveat) }}</p>
      </section>

      <section class="fi-section">
        <h3 class="g-eyebrow fi-h">{{ ui.evidenceDocs }}</h3>
        <div class="g-row">
          <button v-for="doc in flag.evidence_doc_ids" :key="doc" type="button" class="g-chip fi-doc" :title="doc" @click="openEvidence(doc)">
            <GIcon name="file" :size="13" /><span>{{ docTitle(doc) }}</span>
          </button>
        </div>
      </section>

      <section class="fi-section">
        <div class="fi-sec-head">
          <h3 class="g-eyebrow">{{ t.flags.dispositionHeading }}</h3>
          <span v-if="!canRecord" class="g-tag"><GIcon name="lock" :size="12" />{{ ui.readOnly }}</span>
        </div>

        <div v-if="draft" class="fi-form">
          <div class="fi-statuses" role="radiogroup" :aria-label="t.flags.statusLabel">
            <label v-for="key in statusKeys" :key="key" class="fi-status" :class="{ 'is-on': draft.status === key }">
              <input v-model="draft.status" type="radio" :value="key" :name="`status-${flag.flag_id}`" :disabled="!canRecord" />
              <span>{{ t.flags.statuses[key] }}</span>
            </label>
          </div>
          <textarea
            v-model="draft.note"
            class="g-textarea"
            rows="3"
            :placeholder="t.flags.notePlaceholder"
            :disabled="!canRecord"
            :aria-label="t.flags.notePlaceholder"
          />
          <div v-if="draft.error" class="g-callout g-callout--danger" role="alert">
            <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
            <div class="g-callout-body">{{ draft.error }}</div>
          </div>
          <div class="g-row g-row--between">
            <span class="g-hint">{{ canRecord ? "" : previewOnly && isPlanner ? t.flags.previewActionDisabledHint : t.flags.analystReadOnlyNote }}</span>
            <button type="button" class="g-btn g-btn--primary" :disabled="!canRecord || draft.busy" @click="submitDisposition(flag.flag_id)">
              <span v-if="draft.busy" class="g-spin" /><GIcon v-else name="check" :size="15" />{{ t.flags.saveDisposition }}
            </button>
          </div>
        </div>

        <ol class="fi-timeline">
          <li v-if="history.length === 0" class="is-pending">
            <span class="fi-tl-dot" />
            <div>
              <div class="fi-tl-title">{{ ui.pending }}</div>
              <div class="fi-tl-meta">{{ t.flags.noDisposition }}</div>
            </div>
          </li>
          <li v-for="(h, i) in history" :key="h.audit_id" :class="{ 'is-current': i === 0 }">
            <span class="fi-tl-dot" />
            <div>
              <div class="fi-tl-title">
                {{ t.flags.statuses[h.status] ?? h.status }}
                <code>#{{ h.audit_id }}</code>
              </div>
              <div class="fi-tl-meta">{{ h.actor_name }} · {{ fmtTime(h.recorded_at) }} UTC</div>
              <p class="fi-tl-note">{{ h.note }}</p>
            </div>
          </li>
        </ol>
      </section>
      </div>

      <footer class="fi-foot">
        <div class="fi-rev">
          <label class="g-label" :for="`rev-${flag.flag_id}`">{{ t.flags.revisionLabel }}</label>
          <select
            v-if="revisions"
            :id="`rev-${flag.flag_id}`"
            v-model="state.selectedRevision[flag.flag_id]"
            class="g-select g-select--sm"
          >
            <option v-for="(rev, idx) in revisions" :key="rev.revision_id" :value="rev.revision_id">
              {{ rev.revision_id }} · {{ fmtTime(rev.evaluated_at) }}{{ idx === revisions.length - 1 ? ` (${t.flags.latestRevision})` : "" }}
            </option>
          </select>
          <button v-else :id="`rev-${flag.flag_id}`" type="button" class="g-btn g-btn--sm" @click="loadRevisions(flag.flag_id)">
            <GIcon name="history" :size="14" />{{ t.flags.loadRevisions }}
          </button>
        </div>
        <div class="g-row">
          <button type="button" class="g-btn g-btn--sm" @click="downloadFlagBrief(flag.flag_id, 'md')">
            <GIcon name="file" :size="14" />MD
          </button>
          <button type="button" class="g-btn g-btn--sm g-btn--dark" @click="downloadFlagBrief(flag.flag_id, 'pdf')">
            <GIcon name="download" :size="14" />PDF
          </button>
        </div>
      </footer>
    </template>
  </section>
</template>

<style scoped>
.fi {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.fi-scroll {
  min-height: 0;
  flex: 1;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
}

@media (min-width: 1181px) {
  .fi {
    max-height: calc(100dvh - var(--g-topbar-h) - 84px);
  }
}

.fi-head {
  --tone: var(--g-accent);
  --tone-soft: var(--g-accent-soft);
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 16px 10px 18px;
}

.fi-head[data-tone="danger"] {
  --tone: var(--g-danger);
  --tone-soft: var(--g-danger-soft);
}

.fi-head[data-tone="warn"] {
  --tone: var(--g-warn);
  --tone-soft: var(--g-warn-soft);
}

.fi-icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 11px;
  color: var(--tone);
  background: var(--tone-soft);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--tone) 22%, transparent);
}

.fi-head-text {
  flex: 1;
  min-width: 0;
}

.fi-head .g-eyebrow {
  color: var(--tone);
}

.fi-title {
  margin-top: 2px;
  font-size: 18px;
  font-weight: 680;
  letter-spacing: -0.024em;
}

.fi-loc {
  margin-top: 2px;
  font-size: 12px;
  color: var(--g-ink-3);
  overflow-wrap: anywhere;
}

.fi-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 0 18px 14px;
}

.fi-section {
  padding: 16px 18px;
  border-top: 1px solid var(--g-line);
}

.fi-h {
  margin-bottom: 10px;
}

.fi-sec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.fi-rule {
  margin: 0;
  padding: 10px 14px;
  border-left: 3px solid var(--g-ink);
  border-radius: 0 8px 8px 0;
  background: var(--g-inset);
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--g-ink);
}

.fi-meters {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 16px 24px;
  margin-bottom: 12px;
}

.fi-near {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
  color: var(--g-ink-2);
}

.fi-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.fi-statuses {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}

.fi-doc {
  max-width: 100%;
  height: auto;
  min-height: 30px;
  padding-block: 5px;
  border-radius: 10px;
  text-align: left;
  white-space: normal;
}

.fi-status {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid var(--g-line-2);
  background: var(--g-sheet);
  font-size: 12.5px;
  font-weight: 560;
  color: var(--g-ink-2);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s, color 0.15s;
}

.fi-status input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}

.fi-status::before {
  content: "";
  flex: none;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  border: 1.5px solid var(--g-line-3);
  transition: border 0.15s, background 0.15s;
}

.fi-status.is-on {
  border-color: var(--g-accent-line);
  background: var(--g-accent-soft);
  color: var(--g-accent-ink);
}

.fi-status.is-on::before {
  border: 4px solid var(--g-accent);
}

.fi-status:has(input:disabled) {
  cursor: not-allowed;
  opacity: 0.65;
}

.fi-status:has(input:focus-visible) {
  box-shadow: var(--g-ring);
}

.fi-timeline {
  display: flex;
  flex-direction: column;
  margin: 16px 0 0;
  padding: 0;
  list-style: none;
}

.fi-timeline li {
  position: relative;
  display: flex;
  gap: 12px;
  padding-bottom: 14px;
}

.fi-timeline li:not(:last-child)::before {
  content: "";
  position: absolute;
  left: 5px;
  top: 14px;
  bottom: 0;
  width: 2px;
  background: var(--g-line-2);
}

.fi-tl-dot {
  flex: none;
  width: 12px;
  height: 12px;
  margin-top: 3px;
  border-radius: 50%;
  background: var(--g-sheet);
  border: 2px solid var(--g-line-3);
}

.is-current .fi-tl-dot {
  border-color: var(--g-accent);
  background: var(--g-accent);
  box-shadow: 0 0 0 3px var(--g-accent-soft);
}

.is-pending .fi-tl-dot {
  border-style: dashed;
}

.fi-tl-title {
  font-size: 13px;
  font-weight: 620;
}

.fi-tl-title code {
  margin-left: 6px;
  font-size: 11px;
  color: var(--g-ink-3);
}

.fi-tl-meta {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.fi-tl-note {
  margin-top: 4px;
  font-size: 12.5px;
  color: var(--g-ink-2);
}

.fi-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 18px;
  border-top: 1px solid var(--g-line);
  background: var(--g-inset);
}

.fi-rev {
  display: flex;
  align-items: center;
  flex: 1 1 280px;
  gap: 8px;
  min-width: 0;
}

.fi-rev .g-select {
  flex: 1;
  min-width: 0;
  font-family: var(--g-mono);
  font-size: 11.5px;
}
</style>
