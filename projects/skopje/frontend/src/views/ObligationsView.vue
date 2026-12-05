<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon, SegmentedControl, type SegValue } from "@genai-cities/genie-ui";
import { computed } from "vue";
import {
  advanceObligation,
  chatIndexLabel,
  daysUntil,
  effectiveStatus,
  filteredObligations,
  fmtDate,
  municipalityName,
  obligationStats,
  state,
  statusLabel,
  t,
  ui,
  unfulfilled,
} from "../store.ts";
import type { Obligation, ObligationFilter } from "../types.ts";
import { fill } from "../ui-copy.ts";

const isApprover = computed(() => state.role === "cadastre_approver");
const canEdit = computed(() => state.role !== "gis_planner");

const filterOptions = computed(() => {
  const s = obligationStats.value;
  return [
    { value: "all", label: `${t.value.obligations.filterAll} · ${state.obligations.length}` },
    { value: "overdue", label: `${t.value.obligations.overdue} · ${s.overdue}` },
    { value: "planned", label: `${t.value.obligations.planned} · ${s.planned}` },
    { value: "executed", label: `${ui.value.oblExecutedShort} · ${s.executed}` },
    { value: "verified", label: `${ui.value.oblVerifiedShort} · ${s.verified}` },
  ];
});

const stats = computed(() => {
  const s = obligationStats.value;
  return [
    { key: "overdue", label: t.value.obligations.overdue, value: s.overdue, tone: "danger" },
    { key: "planned", label: t.value.obligations.planned, value: s.planned, tone: "warn" },
    { key: "executed", label: ui.value.oblExecutedShort, value: s.executed, tone: "info" },
    { key: "verified", label: ui.value.oblVerifiedShort, value: s.verified, tone: "ok" },
    { key: "excluded", label: ui.value.excludedTrees, value: s.excludedTrees, tone: "plain" },
  ];
});

function setFilter(value: SegValue) {
  state.oblFilter = value as ObligationFilter;
}

function tone(o: Obligation) {
  const s = effectiveStatus(o);
  return s === "overdue" ? "danger" : s === "verified" ? "ok" : s === "executed" ? "info" : "warn";
}

function dueText(o: Obligation) {
  const d = daysUntil(o.due_date);
  if (d === null) return ui.value.noDue;
  return d < 0 ? fill(ui.value.overdueBy, { d: -d }) : fill(ui.value.dueIn, { d });
}

function needsVerification(o: Obligation) {
  return o.status === "executed" || (o.status === "verified" && unfulfilled(o) > 0);
}

function pct(o: Obligation) {
  return o.required_trees ? Math.min(100, Math.round((o.verified_trees / o.required_trees) * 100)) : 0;
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.oblTitle }}</h1>
        <p class="g-page-desc">{{ ui.oblDesc }}</p>
      </div>
    </div>

    <section class="g-sheet">
      <div class="g-stat-grid obl-stats" style="--stat-min: 130px">
        <button
          v-for="s in stats"
          :key="s.key"
          type="button"
          class="g-stat g-stat--btn"
          :class="`is-${s.tone}`"
          :aria-pressed="s.key !== 'excluded' && state.oblFilter === s.key"
          @click="setFilter(s.key === 'excluded' ? 'all' : state.oblFilter === s.key ? 'all' : s.key)"
        >
          <span class="g-stat-inner">
            <span class="g-stat-label">{{ s.label }}</span>
            <span class="g-stat-value">{{ s.value }}</span>
          </span>
        </button>
      </div>
    </section>

    <div class="g-callout g-callout--accent">
      <span class="g-callout-icon"><GIcon name="shield" :size="16" /></span>
      <div class="g-callout-body">
        {{ t.obligations.antiGreenwashBanner }}
      </div>
    </div>

    <section class="g-sheet">
      <header class="g-sheet-head reg-head">
        <div>
          <h2 class="g-sheet-title">{{ t.obligations.title }}</h2>
          <p v-if="!canEdit" class="g-sheet-sub"><GIcon name="lock" :size="12" />{{ ui.oblReadOnly }}</p>
          <p v-else-if="!isApprover" class="g-sheet-sub"><GIcon name="lock" :size="12" />{{ ui.oblVerifyRole }}</p>
        </div>
        <div class="filter g-hide-sm">
          <SegmentedControl :model-value="state.oblFilter" :options="filterOptions" :aria-label="t.obligations.colStatus" size="sm" @update:model-value="setFilter" />
        </div>
        <div class="g-only-sm filter-sm">
          <div class="filter-chips" role="group" :aria-label="t.obligations.colStatus">
            <button
              v-for="f in filterOptions"
              :key="f.value"
              type="button"
              class="g-chip"
              :aria-pressed="state.oblFilter === f.value"
              @click="setFilter(f.value)"
            >
              {{ f.label }}
            </button>
          </div>
        </div>
      </header>

      <p v-if="!filteredObligations.length" class="reg-empty">{{ ui.oblEmpty }}</p>
      <ul v-else class="reg">
        <li v-for="o in filteredObligations" :key="o.obligation_id" class="obl" :class="`is-${tone(o)}`">
          <span class="obl-rail" aria-hidden="true" />

          <div class="obl-id">
            <div class="obl-top">
              <code class="obl-code">{{ o.obligation_id }}</code>
              <span class="obl-status">{{ statusLabel(effectiveStatus(o)) }}</span>
              <span v-if="o.status !== effectiveStatus(o)" class="obl-raw">· {{ statusLabel(o.status) }}</span>
            </div>
            <div class="obl-what">
              <strong>{{ o.required_trees }} ×</strong> <em>{{ o.species_canonical }}</em>
            </div>
            <div class="obl-where">
              <GIcon name="pin" :size="12" />
              <span class="g-truncate">{{ municipalityName(o.municipality_id, o) }} · {{ o.ko_display }} · KP {{ o.kp }}</span>
            </div>
            <div class="obl-tags">
              <span class="g-tag g-tag--mono">{{ o.permit_no }}</span>
              <span v-if="o.counted_in_official_cadastre" class="g-tag g-tag--ok"><GIcon name="check" :size="11" />{{ t.obligations.countedTag }}</span>
              <span v-else class="g-tag g-tag--warn"><GIcon name="lock" :size="11" />{{ t.obligations.excludedTag }}</span>
              <span
                v-if="o.chat_index_status && o.chat_index_status !== 'not_applicable'"
                class="g-tag g-tag--outline"
                :class="{ 'g-tag--danger': o.chat_index_status === 'pending_retry' }"
              >
                {{ ui.chatIndex }} · {{ chatIndexLabel(o.chat_index_status) }}
              </span>
            </div>
          </div>

          <div class="obl-progress">
            <div class="obl-bar" role="progressbar" :aria-valuenow="o.verified_trees" aria-valuemin="0" :aria-valuemax="o.required_trees" :aria-label="ui.treesVerifiedLabel">
              <span :style="{ width: `${pct(o)}%` }" />
            </div>
            <div class="obl-prog-text">
              <span>{{ fill(ui.verifiedOf, { v: o.verified_trees, r: o.required_trees }) }}</span>
              <span v-if="unfulfilled(o)" class="obl-rem">{{ unfulfilled(o) }} {{ t.obligations.remShort }}</span>
            </div>
            <div class="obl-due" :class="{ 'is-late': effectiveStatus(o) === 'overdue' }">
              <GIcon name="calendar" :size="12" />
              <span>{{ fmtDate(o.due_date) }}</span>
              <span v-if="o.status !== 'verified'" class="obl-due-rel">{{ dueText(o) }}</span>
            </div>
          </div>

          <div class="obl-actions">
            <template v-if="o.status === 'planned' || o.status === 'overdue'">
              <button
                type="button"
                class="g-btn g-btn--sm"
                :disabled="!canEdit || state.oblBusy !== null"
                @click="advanceObligation(o.obligation_id, 'executed')"
              >
                <span v-if="state.oblBusy === o.obligation_id" class="g-spin" /><GIcon v-else name="check" :size="13" />
                {{ t.obligations.markExecutedBtn }}
              </button>
            </template>
            <template v-else-if="needsVerification(o)">
              <div class="verify">
                <label class="verify-count">
                  <span class="g-sr-only">{{ ui.treesVerifiedLabel }}</span>
                  <input
                    v-model.number="state.verifyCounts[o.obligation_id]"
                    class="g-input g-input--sm g-input--mono"
                    type="number"
                    min="1"
                    :max="o.required_trees"
                    :disabled="!isApprover"
                  />
                  <span>/ {{ o.required_trees }}</span>
                </label>
                <input
                  v-model="state.verifyNotes[o.obligation_id]"
                  class="g-input g-input--sm"
                  :placeholder="t.obligations.fieldNotePlaceholder"
                  :aria-label="t.obligations.fieldNotePlaceholder"
                  :disabled="!isApprover"
                />
              </div>
              <button
                type="button"
                class="g-btn g-btn--sm g-btn--primary"
                :disabled="!isApprover || state.oblBusy !== null"
                @click="advanceObligation(o.obligation_id, 'verified')"
              >
                <span v-if="state.oblBusy === o.obligation_id" class="g-spin" /><GIcon v-else name="tree" :size="13" />
                {{ o.status === "verified" ? ui.verifyRemaining : t.obligations.verifyIntoCadastreBtn }}
              </button>
            </template>
            <span v-else class="obl-done"><GIcon name="check" :size="13" />{{ t.obligations.verified }}</span>
          </div>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.g-stat.is-danger .g-stat-value {
  color: var(--g-danger);
}

.g-stat.is-warn .g-stat-value {
  color: var(--g-warn);
}

.g-stat.is-info .g-stat-value {
  color: var(--g-info);
}

.g-stat.is-ok .g-stat-value {
  color: var(--g-ok);
}

.reg-head {
  flex-wrap: wrap;
  gap: 10px;
}

.filter {
  max-width: 100%;
  overflow-x: auto;
}

.filter-sm {
  width: 100%;
}

.filter-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.reg-empty {
  padding: 18px;
  font-size: 13px;
  color: var(--g-ink-3);
}

.reg {
  margin: 0;
  padding: 0;
  list-style: none;
}

.obl {
  --tone: var(--g-warn);
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) 252px;
  gap: 14px 22px;
  align-items: center;
  padding: 14px 18px 14px 22px;
  border-top: 1px solid var(--g-line);
}

.obl.is-danger {
  --tone: var(--g-danger);
  background: linear-gradient(90deg, color-mix(in srgb, var(--g-danger) 7%, transparent), transparent 44%);
}

.obl.is-ok {
  --tone: var(--g-ok);
}

.obl.is-info {
  --tone: var(--g-info);
}

.obl-rail {
  position: absolute;
  top: 14px;
  bottom: 14px;
  left: 9px;
  width: 3px;
  border-radius: 3px;
  background: var(--tone);
}

.obl-id {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.obl-top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.obl-code {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.obl-status {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--tone);
}

.obl-raw {
  font-size: 11px;
  font-weight: 600;
  color: var(--g-ink-3);
}

.obl-what {
  font-size: 15px;
  color: var(--g-ink);
}

.obl-what strong {
  font-weight: 680;
  font-variant-numeric: tabular-nums;
}

.obl-what em {
  color: var(--g-ink-2);
}

.obl-where {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  font-size: 12.5px;
  color: var(--g-ink-2);
}

.obl-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 3px;
}

.obl-progress {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.obl-bar {
  height: 7px;
  border-radius: 7px;
  background: var(--g-inset-2);
  overflow: hidden;
}

.obl-bar span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--g-ok);
  transition: width 0.35s var(--g-ease);
}

.obl-prog-text {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: var(--g-ink-2);
  font-variant-numeric: tabular-nums;
}

.obl-rem {
  color: var(--g-ink-3);
}

.obl-due {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--g-ink-2);
  font-variant-numeric: tabular-nums;
}

.obl-due-rel {
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--g-inset);
  font-size: 11px;
  font-weight: 650;
  color: var(--g-ink-2);
}

.obl-due.is-late .obl-due-rel {
  background: var(--g-danger-soft);
  color: var(--g-danger);
}

.obl-actions {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 6px;
}

.verify {
  display: flex;
  gap: 6px;
}

.verify-count {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 4px;
  font-family: var(--g-mono);
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.verify-count .g-input {
  width: 54px;
}

.verify > .g-input {
  flex: 1;
  min-width: 0;
}

.obl-done {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 650;
  color: var(--g-ok);
}

@media (max-width: 1100px) {
  .obl {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }

  .obl-actions {
    grid-column: 1 / -1;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    justify-content: flex-end;
  }

  .verify {
    flex: 1;
    min-width: 240px;
  }
}

@media (max-width: 640px) {
  .obl-stats > :last-child {
    grid-column: 1 / -1;
  }

  .obl {
    grid-template-columns: minmax(0, 1fr);
    padding: 14px 14px 14px 20px;
  }

  .obl-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .verify {
    min-width: 0;
  }
}
</style>
