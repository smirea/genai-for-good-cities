<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { auditActionLabel, auditDetailLabel, fieldLabel, flagLabel, fmtTime, roleName, shortStatus, state, t, ui } from "../store.ts";
import type { AuditEntry } from "../types.ts";

const STYLE: Array<[RegExp, string, string]> = [
  [/approve|verif|commit/, "check", "ok"],
  [/reject|retract|denied|forbid/, "x", "danger"],
  [/extract|upload|ingest/, "upload", "info"],
  [/match/, "diff", "accent"],
  [/edit|update|status/, "sliders", "warn"],
  [/reconcile|outbox|index/, "refresh", "info"],
];

function look(action: string): { icon: string; tone: string } {
  const hit = STYLE.find(([re]) => re.test(action));
  return hit ? { icon: hit[1], tone: hit[2] } : { icon: "dot", tone: "plain" };
}

function detailValue(key: string, v: unknown): string {
  if (Array.isArray(v)) return v.map((x) => (key.startsWith("uncertainty_flags") ? flagLabel(String(x)) : String(x))).join(", ");
  if (v && typeof v === "object") return Object.keys(v).map(fieldLabel).join(", ");
  if (key === "status" || key === "from_status") return shortStatus(String(v));
  return String(v);
}

function details(e: AuditEntry): Array<{ key: string; label: string; value: string }> {
  return Object.entries(e.detail ?? {})
    .filter(([, v]) => v !== null && v !== "" && !(Array.isArray(v) && !v.length))
    .slice(0, 4)
    .map(([k, v]) => ({ key: k, label: auditDetailLabel(k), value: detailValue(k, v) }));
}
</script>

<template>
  <div class="audit">
    <div class="audit-head">
      <span class="audit-count"><GIcon name="lock" :size="11" />{{ state.audit.length }} {{ t.audit.recentEvents }}</span>
    </div>
    <p v-if="!state.audit.length" class="audit-empty">{{ ui.auditEmpty }}</p>
    <ol v-else class="tl">
      <li v-for="e in state.audit" :key="e.audit_id" class="tl-item" :class="`is-${look(e.action).tone}`">
        <span class="tl-node"><GIcon :name="look(e.action).icon" :size="12" /></span>
        <div class="tl-body">
          <div class="tl-top">
            <span class="tl-action" :title="e.action">{{ auditActionLabel(e.action) }}</span>
            <time class="tl-time" :datetime="e.timestamp">{{ fmtTime(e.timestamp) }}</time>
          </div>
          <div class="tl-target">
            <span class="tl-type">{{ ui.auditTargets[e.target_type] ?? e.target_type }}</span>
            <code>{{ e.target_id }}</code>
          </div>
          <div class="tl-actor">
            <GIcon name="user" :size="11" />{{ e.actor_name }}
            <span v-if="e.actor_roles?.length">· {{ e.actor_roles.map(roleName).join(", ") }}</span>
          </div>
          <ul v-if="details(e).length" class="tl-detail">
            <li v-for="d in details(e)" :key="d.key" :title="d.key"><span class="tl-k">{{ d.label }}</span> {{ d.value }}</li>
          </ul>
        </div>
        <span class="tl-id g-mono">#{{ e.audit_id }}</span>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.audit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 14px;
}

.audit-count {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--g-ink-3);
}

.audit-empty {
  font-size: 13px;
  color: var(--g-ink-3);
}

.tl {
  position: relative;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tl::before {
  position: absolute;
  top: 6px;
  bottom: 6px;
  left: 12px;
  width: 2px;
  background: var(--g-line);
  content: "";
}

.tl-item {
  --tone: var(--g-ink-3);
  --soft: var(--g-inset-2);
  position: relative;
  display: flex;
  gap: 12px;
  padding-bottom: 16px;
}

.tl-item.is-ok {
  --tone: var(--g-ok);
  --soft: var(--g-ok-soft);
}

.tl-item.is-danger {
  --tone: var(--g-danger);
  --soft: var(--g-danger-soft);
}

.tl-item.is-info {
  --tone: var(--g-info);
  --soft: var(--g-info-soft);
}

.tl-item.is-warn {
  --tone: var(--g-warn);
  --soft: var(--g-warn-soft);
}

.tl-item.is-accent {
  --tone: var(--g-accent);
  --soft: var(--g-accent-soft);
}

.tl-node {
  position: relative;
  display: grid;
  flex: none;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--soft);
  color: var(--tone);
  box-shadow:
    0 0 0 3px var(--g-sheet),
    inset 0 0 0 1px color-mix(in srgb, var(--tone) 30%, transparent);
}

.tl-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  padding-top: 3px;
}

.tl-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.tl-action {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--g-ink);
}

.tl-time {
  flex: none;
  font-size: 11px;
  color: var(--g-ink-3);
  font-variant-numeric: tabular-nums;
}

.tl-target {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--g-ink-2);
}

.tl-type {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.tl-actor {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--g-ink-2);
}

.tl-actor .g-mono {
  font-size: 10.5px;
  color: var(--g-ink-3);
}

.tl-detail {
  margin: 4px 0 0;
  padding: 6px 8px;
  border-radius: 7px;
  background: var(--g-inset);
  list-style: none;
}

.tl-detail li {
  font-size: 11px;
  line-height: 1.55;
  color: var(--g-ink-2);
  overflow-wrap: anywhere;
}

.tl-k {
  font-weight: 650;
  color: var(--g-ink-3);
}

.tl-k::after {
  content: ":";
}

.tl-id {
  flex: none;
  padding-top: 5px;
  font-size: 10.5px;
  color: var(--g-ink-4);
}
</style>
