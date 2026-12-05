<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { fmt, fmtDate, t, ui } from "../store.ts";
import type { Proposal } from "../types.ts";
import { fill } from "../ui-copy.ts";

const props = defineProps<{ proposal: Proposal }>();

const heldRemovals = computed(() => {
  const p = props.proposal;
  if (p.proposed_cadastre_actions.length || p.cadastral_municipality_ko || p.candidate_parcels.length < 2) return 0;
  return (p.field_provenance ?? [])
    .filter((f) => f.field === "approved_removals")
    .reduce((sum, f) => sum + Number((f.value as { count?: number } | null)?.count ?? 0), 0);
});
</script>

<template>
  <section class="sd" :aria-label="ui.splitTitle">
    <div class="sd-head">
      <div>
        <h3 class="sd-title"><GIcon name="diff" :size="15" />{{ ui.splitTitle }}</h3>
        <p class="sd-sub">{{ ui.splitSub }}</p>
      </div>
    </div>

    <div class="sd-grid">
      <div class="sd-col sd-col--cad">
        <div class="sd-col-head">
          <span class="sd-col-icon"><GIcon name="tree" :size="15" /></span>
          <span>
            <strong>{{ ui.cadastreCol }}</strong>
            <small>{{ ui.cadastreColSub }}</small>
          </span>
        </div>
        <div v-if="heldRemovals" class="sd-held">
          <GIcon name="clock" :size="14" />
          <span>
            <strong>{{ heldRemovals === 1 ? ui.heldRemovalsOne : fill(ui.heldRemovalsMany, { n: heldRemovals }) }}</strong>
            <small>{{ ui.heldHint }}</small>
          </span>
        </div>
        <p v-else-if="!proposal.proposed_cadastre_actions.length" class="sd-none">{{ t.review.noActions }}</p>
        <ul v-else class="sd-lines">
          <li v-for="(a, i) in proposal.proposed_cadastre_actions" :key="i" class="sd-line sd-line--minus">
            <span class="sd-sign" aria-hidden="true">−</span>
            <div class="sd-body">
              <div class="sd-main">
                <strong>{{ ui.removeTree }} × {{ a.requested_count ?? 1 }}</strong>
                <em>{{ a.species_canonical }}</em>
              </div>
              <div class="sd-facts">
                <span v-if="a.dbh_cm">{{ ui.dbh }} {{ fmt(a.dbh_cm, 1) }} cm</span>
                <span v-if="a.circumference_cm">{{ ui.circumference }} {{ fmt(a.circumference_cm, 2) }} cm</span>
                <span v-if="a.ko_display">{{ a.ko_display }} · KP {{ a.kp }}</span>
              </div>
              <div class="sd-tags">
                <code v-for="id in a.tree_ids ?? []" :key="id" class="sd-id">{{ id }}</code>
                <span v-if="a.removal_stage_on_approve" class="sd-stage" :title="a.removal_stage_on_approve">{{ ui.codeLabels[a.removal_stage_on_approve] ?? a.removal_stage_on_approve }}</span>
                <span v-if="a.source_locator" class="sd-loc"><GIcon name="file" :size="11" />{{ a.source_locator }}</span>
              </div>
            </div>
          </li>
        </ul>
      </div>

      <div class="sd-gate" aria-hidden="true">
        <span class="sd-gate-line" />
        <span class="sd-gate-badge"><GIcon name="shield" :size="13" /></span>
        <span class="sd-gate-line" />
      </div>

      <div class="sd-col sd-col--obl">
        <div class="sd-col-head">
          <span class="sd-col-icon"><GIcon name="calendar" :size="15" /></span>
          <span>
            <strong>{{ ui.obligationCol }}</strong>
            <small>{{ ui.obligationColSub }}</small>
          </span>
        </div>
        <p v-if="!proposal.proposed_obligation_actions.length" class="sd-none">{{ t.review.noActions }}</p>
        <ul v-else class="sd-lines">
          <li v-for="(o, i) in proposal.proposed_obligation_actions" :key="i" class="sd-line sd-line--plus">
            <span class="sd-sign" aria-hidden="true">+</span>
            <div class="sd-body">
              <div class="sd-main">
                <strong>{{ ui.plantObligation }} × {{ o.required_trees }}</strong>
                <em>{{ o.species_canonical }}</em>
              </div>
              <div class="sd-facts">
                <span>{{ o.due_date ? `${ui.due} ${fmtDate(o.due_date)}` : ui.noDue }}</span>
                <span>{{ o.ko_display === "UNRESOLVED_KO" ? t.review.missingKo : o.ko_display }} · KP {{ o.kp }}</span>
              </div>
              <div class="sd-tags">
                <code class="sd-stage">{{ ui.willBePlanned }}</code>
                <span v-if="o.target_register" class="sd-id" :title="o.target_register">{{ ui.codeLabels[o.target_register] ?? o.target_register }}</span>
                <span v-if="o.source_locator" class="sd-loc"><GIcon name="file" :size="11" />{{ o.source_locator }}</span>
              </div>
            </div>
          </li>
        </ul>
        <p class="sd-note"><GIcon name="lock" :size="11" />{{ t.review.obligationExclusionNote }}</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.sd-title {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 14px;
  font-weight: 650;
  color: var(--g-ink);
}

.sd-sub {
  max-width: 70ch;
  margin-top: 3px;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--g-ink-3);
}

.sd-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 26px minmax(0, 1fr);
  gap: 0;
  margin-top: 12px;
}

.sd-col {
  --tone: var(--g-danger);
  --soft: var(--g-danger-soft);
  --line: var(--g-danger-line);
  display: flex;
  flex-direction: column;
  min-width: 0;
  border-radius: 12px;
  background: var(--g-sheet);
  box-shadow: inset 0 0 0 1px var(--g-line);
  overflow: hidden;
}

.sd-col--obl {
  --tone: var(--g-warn);
  --soft: var(--g-warn-soft);
  --line: var(--g-warn-line);
}

.sd-col-head {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--g-line);
  background: linear-gradient(180deg, var(--soft), transparent);
}

.sd-col-head strong {
  display: block;
  font-size: 13px;
  font-weight: 650;
  color: var(--g-ink);
}

.sd-col-head small {
  display: block;
  font-size: 11.5px;
  color: var(--tone);
  font-weight: 600;
}

.sd-col-icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--soft);
  color: var(--tone);
  box-shadow: inset 0 0 0 1px var(--line);
}

.sd-none {
  padding: 14px 12px;
  font-size: 12.5px;
  color: var(--g-ink-3);
}

.sd-held {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin: 10px;
  padding: 10px 12px;
  border: 1px dashed var(--g-warn-line);
  border-radius: 10px;
  background: var(--g-warn-soft);
  color: var(--g-warn);
}

.sd-held .g-icon {
  flex: none;
  margin-top: 2px;
}

.sd-held span {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sd-held strong {
  font-size: 13px;
  font-weight: 650;
}

.sd-held small {
  font-size: 12px;
  color: var(--g-ink-2);
}

.sd-lines {
  margin: 0;
  padding: 0;
  list-style: none;
}

.sd-line {
  display: flex;
  gap: 0;
  border-bottom: 1px solid var(--g-line);
  font-size: 12.5px;
}

.sd-line:last-child {
  border-bottom: 0;
}

.sd-sign {
  flex: none;
  width: 26px;
  padding-top: 10px;
  background: var(--soft);
  color: var(--tone);
  font-family: var(--g-mono);
  font-size: 14px;
  font-weight: 700;
  text-align: center;
}

.sd-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  padding: 9px 11px;
}

.sd-main {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 7px;
  color: var(--g-ink);
}

.sd-main strong {
  font-weight: 650;
}

.sd-main em {
  color: var(--g-ink-2);
}

.sd-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 10px;
  font-size: 11.5px;
  color: var(--g-ink-3);
  font-variant-numeric: tabular-nums;
}

.sd-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  margin-top: 2px;
}

.sd-id,
.sd-stage {
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--g-inset-2);
  font-size: 10.5px;
  color: var(--g-ink-2);
  overflow-wrap: anywhere;
}

.sd-stage {
  background: var(--soft);
  color: var(--tone);
  box-shadow: inset 0 0 0 1px var(--line);
}

.sd-loc {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-family: var(--g-mono);
  font-size: 10.5px;
  color: var(--g-ink-3);
}

.sd-note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: auto;
  padding: 9px 12px;
  border-top: 1px dashed var(--line);
  background: var(--soft);
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--tone);
}

.sd-note :deep(.g-icon) {
  flex: none;
  margin-top: 2px;
}

.sd-gate {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px 0;
}

.sd-gate-line {
  flex: 1;
  width: 0;
  border-left: 2px dashed var(--g-line-3);
}

.sd-gate-badge {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  margin: 4px 0;
  border-radius: 50%;
  background: var(--g-btn-dark-bg);
  color: var(--g-btn-dark-ink);
}

@media (max-width: 900px) {
  .sd-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .sd-gate {
    flex-direction: row;
    height: 26px;
    padding: 0 10px;
  }

  .sd-gate-line {
    width: auto;
    height: 0;
    border-left: 0;
    border-top: 2px dashed var(--g-line-3);
  }

  .sd-gate-badge {
    margin: 0 4px;
  }
}
</style>
