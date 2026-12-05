<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { EmptyState, GIcon, ProgressRing, SegmentedControl } from "@genai-cities/genie-ui";
import { computed, ref, watch } from "vue";
import StaleBanner from "../components/StaleBanner.vue";
import {
  districtName,
  fieldLabel,
  fieldValue,
  inspectProfile,
  loadQueue,
  PATCHABLE_FIELDS,
  runScenarios,
  signInAdvisor,
  signInWithBearer,
  signOutAdvisor,
  state,
  submitPatch,
  t,
  tierTone,
  ui,
} from "../store.ts";
import type { AdvisorProfileSummary, AdvisorRole } from "../types.ts";
import { fill } from "../ui-copy.ts";

const bearer = ref("");

const DEMO_LABELS_UK: Record<string, string> = {
  "demo-andriy-osbb-pivnichnyi": "Синтетичний приклад: Андрій — панельний будинок ОСББ 1978 р. (Північний, вигаданий)",
  "demo-iryna-bakery-sme": "Синтетичний приклад: Ірина — приміщення невеликої пекарні (Ювілейний, вигаданий)",
};

function queueLabel(p: AdvisorProfileSummary): string {
  if (state.locale === "uk" && DEMO_LABELS_UK[p.profile_id]) return DEMO_LABELS_UK[p.profile_id]!;
  return p.label ?? p.profile_id;
}

const roleOptions = computed(() => [
  { value: "energy_advisor", label: ui.value.roleAdvisor },
  { value: "municipal_energy_manager", label: ui.value.roleManager },
]);

const profile = computed(() => (state.advisor ? state.profile : null));
const selectedId = computed(() => profile.value?.profile_id ?? null);
const latestRun = computed(() => state.advisorRuns.find((r) => r.profile_id === selectedId.value) ?? null);

const rows = computed(() =>
  Object.entries(profile.value?.fields ?? {}).map(([key, rec]) => ({
    key,
    rec,
    verified: rec.advisor_verified_value !== null && rec.advisor_verified_value !== undefined,
  })),
);

const notes = computed(() => [...(profile.value?.advisor_notes ?? [])].sort((a, b) => b.resulting_version - a.resulting_version));

const enumOptions = computed<Record<string, Record<string, string>>>(() => ({
  heating_system: ui.value.heatingOptions,
  legal_form: ui.value.legalFormOptions,
  has_building_itp: { true: ui.value.yes, false: ui.value.no },
}));

watch(
  () => state.patch.field,
  (field) => {
    const current = profile.value?.fields[field]?.value;
    state.patch.value = current === null || current === undefined ? "" : String(current);
  },
);

function onRole(v: unknown) {
  void signInAdvisor(v as AdvisorRole);
}

async function useBearer() {
  if (await signInWithBearer(bearer.value)) bearer.value = "";
}

function ringTone(score: number) {
  return score >= 80 ? "ok" : score >= 50 ? "warn" : "danger";
}

function trackIcon(track: string): string {
  return track === "sme_premises" ? "battery" : track === "municipal_building" ? "users" : "building";
}

function when(ts: string): string {
  return new Date(ts).toLocaleString(state.locale === "uk" ? "uk-UA" : "en-GB", { dateStyle: "medium", timeStyle: "short" });
}

async function runForProfile() {
  await runScenarios(true);
}

async function openScenarios() {
  state.view = "scenarios";
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.advisorTitle }}</h1>
        <p class="g-page-desc">{{ ui.advisorDesc }}</p>
      </div>
      <div v-if="state.advisor" class="who">
        <SegmentedControl
          v-if="state.advisor.role"
          :model-value="state.advisor.role"
          :options="roleOptions"
          size="sm"
          :disabled="state.authBusy"
          :aria-label="ui.devRole"
          @update:model-value="onRole"
        />
        <button type="button" class="g-btn g-btn--sm g-btn--ghost" @click="signOutAdvisor">
          <GIcon name="logout" :size="14" />{{ t.advisor.signOut }}
        </button>
      </div>
    </div>

    <section v-if="!state.advisor" class="g-sheet signin">
      <div class="signin-hero">
        <span class="signin-icon"><GIcon name="shield-check" :size="22" /></span>
        <div>
          <h2 class="g-title-md">{{ ui.signInTitle }}</h2>
          <p class="signin-intro">{{ t.advisor.intro }}</p>
        </div>
      </div>
      <div class="signin-roles">
        <button type="button" class="role" :disabled="state.authBusy" @click="signInAdvisor('energy_advisor')">
          <span class="role-av">{{ ui.personas.olena.name[0] }}</span>
          <span class="role-text">
            <span class="role-name">{{ t.advisor.signInOlena }}</span>
            <code>energy_advisor</code>
          </span>
          <GIcon name="arrow-right" :size="15" />
        </button>
        <button type="button" class="role" :disabled="state.authBusy" @click="signInAdvisor('municipal_energy_manager')">
          <span class="role-av role-av--alt">EM</span>
          <span class="role-text">
            <span class="role-name">{{ t.advisor.signInManager }}</span>
            <code>municipal_energy_manager</code>
          </span>
          <GIcon name="arrow-right" :size="15" />
        </button>
      </div>
      <form class="signin-oidc" @submit.prevent="useBearer">
        <span class="g-eyebrow"><GIcon name="key" :size="12" /> {{ ui.oidcTitle }}</span>
        <div class="signin-oidc-row">
          <input
            v-model="bearer"
            type="password"
            class="g-input g-input--mono"
            autocomplete="off"
            :placeholder="t.advisor.oidcPlaceholder"
            :aria-label="t.advisor.oidcPlaceholder"
          />
          <button type="submit" class="g-btn g-btn--dark" :disabled="state.authBusy || !bearer.trim()">{{ t.advisor.oidcSignInAction }}</button>
        </div>
      </form>
      <div class="g-sheet-section">
        <div v-if="state.authError" class="g-callout g-callout--danger" role="alert">
          <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
          <div class="g-callout-body">{{ state.authError }}</div>
        </div>
        <div v-else class="g-callout g-callout--plain">
          <span class="g-callout-icon"><GIcon name="lock" :size="16" /></span>
          <div class="g-callout-body">{{ t.advisor.noAuthWarning }}</div>
        </div>
      </div>
    </section>

    <div v-else class="g-split g-split--left" style="--aside: 340px">
      <section class="g-sheet queue">
        <header class="g-sheet-head">
          <div>
            <h2 class="g-sheet-title">{{ ui.queueTitle }}</h2>
            <p class="g-sheet-sub">{{ state.queue.length }} · {{ t.advisor.colDistrict }}</p>
          </div>
          <button type="button" class="g-btn g-btn--sm g-btn--ghost g-btn--icon" :aria-label="t.advisor.refreshList" :disabled="state.queueLoading" @click="loadQueue">
            <span v-if="state.queueLoading" class="g-spin" /><GIcon v-else name="refresh" :size="14" />
          </button>
        </header>
        <ul class="q-list" role="listbox" :aria-label="ui.queueTitle">
          <li v-for="p in state.queue" :key="p.profile_id">
            <button
              type="button"
              role="option"
              class="q-item"
              :aria-selected="p.profile_id === selectedId"
              :disabled="state.inspecting"
              @click="inspectProfile(p.profile_id)"
            >
              <ProgressRing :value="p.completeness_score" :size="36" :stroke="4" :tone="ringTone(p.completeness_score)">
                <GIcon :name="trackIcon(p.track)" :size="13" />
              </ProgressRing>
              <span class="q-text">
                <span class="q-name">{{ queueLabel(p) }}</span>
                <span class="q-meta">
                  {{ ui.trackOptions[p.track]?.label }} · {{ p.legal_form ? ui.legalFormOptions[p.legal_form] ?? p.legal_form : "—" }}
                </span>
                <span class="q-meta">{{ p.district ? districtName(p.district) : "—" }}</span>
              </span>
              <span class="q-side">
                <span class="g-tag g-tag--mono">v{{ p.version }}</span>
                <span v-if="p.is_synthetic_demo" class="g-tag g-tag--warn">{{ ui.synthetic }}</span>
              </span>
            </button>
          </li>
        </ul>
      </section>

      <div class="insp">
        <section v-if="!profile" class="g-sheet">
          <EmptyState icon="inbox" :title="ui.selectProfileTitle" :body="ui.selectProfileBody" />
        </section>

        <template v-else>
          <section class="g-sheet">
            <header class="g-sheet-head insp-head">
              <div class="insp-title">
                <h2 class="g-title-md">{{ profile.label ?? profile.profile_id }}</h2>
                <div class="insp-tags">
                  <span class="g-tag g-tag--accent g-tag--mono">v{{ profile.version }}</span>
                  <span class="g-tag"><GIcon :name="trackIcon(profile.track)" :size="11" />{{ ui.trackOptions[profile.track]?.label }}</span>
                  <span class="g-tag g-tag--mono">{{ profile.profile_id }}</span>
                  <span v-if="profile.is_synthetic_demo" class="g-tag g-tag--warn">{{ ui.synthetic }}</span>
                </div>
              </div>
              <div class="insp-actions">
                <button type="button" class="g-btn g-btn--sm g-btn--primary" :disabled="state.running" @click="runForProfile">
                  <span v-if="state.running" class="g-spin" /><GIcon v-else name="bolt" :size="14" />
                  {{ fill(ui.runForVersion, { version: profile.version }) }}
                </button>
                <button type="button" class="g-btn g-btn--sm g-btn--ghost" :disabled="!state.run" @click="openScenarios">
                  {{ ui.openScenarios }}<GIcon name="arrow-right" :size="13" />
                </button>
              </div>
            </header>
            <div class="insp-run">
              <span class="g-eyebrow">{{ ui.latestRun }}</span>
              <span v-if="latestRun" class="g-mono">
                {{ latestRun.run_id }} · v{{ latestRun.profile_version }} · {{ latestRun.catalogue_version }}
              </span>
              <span v-else class="g-muted">{{ ui.noRuns }}</span>
            </div>
          </section>

          <StaleBanner />

          <section class="g-sheet">
            <header class="g-sheet-head">
              <div>
                <h3 class="g-sheet-title">{{ ui.compareTitle }}</h3>
                <p class="g-sheet-sub">{{ ui.compareDesc }}</p>
              </div>
            </header>
            <div class="g-table-wrap">
              <table class="g-table cmp">
                <thead>
                  <tr>
                    <th>{{ t.profile.colField }}</th>
                    <th>{{ ui.colUser }}</th>
                    <th>{{ ui.colAdvisor }}</th>
                    <th>{{ ui.colEffective }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in rows" :key="row.key" :class="{ 'is-verified': row.verified }">
                    <td>
                      <div class="cmp-field">{{ fieldLabel(row.key) }}</div>
                    </td>
                    <td>
                      <span class="cmp-user">{{ fieldValue(row.key, row.rec.user_reported_value) }}</span>
                      <span v-if="row.verified" class="cmp-lock" :title="ui.preserved"><GIcon name="lock" :size="11" /></span>
                    </td>
                    <td>
                      <template v-if="row.verified">
                        <span class="cmp-adv">{{ fieldValue(row.key, row.rec.advisor_verified_value) }}</span>
                        <span class="cmp-by">{{ row.rec.verified_by }}</span>
                      </template>
                      <span v-else class="g-muted">—</span>
                    </td>
                    <td>
                      <span class="cmp-eff" :data-tone="tierTone(row.rec.provenance)" :title="t.provenanceLabels[row.rec.provenance] ?? row.rec.provenance">
                        {{ fieldValue(row.key, row.rec.value) }}
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <div class="g-grid-2 lower">
            <form class="g-sheet" @submit.prevent="submitPatch">
              <header class="g-sheet-head">
                <h3 class="g-sheet-title">{{ ui.verifyTitle }}</h3>
                <span class="g-tag g-tag--mono">PATCH · expected_version {{ profile.version }}</span>
              </header>
              <div class="g-sheet-body vf">
                <label class="g-field">
                  <span class="g-label">{{ t.advisor.selectField }}</span>
                  <select v-model="state.patch.field" class="g-select">
                    <option v-for="f in PATCHABLE_FIELDS" :key="f" :value="f">{{ fieldLabel(f) }}</option>
                  </select>
                </label>
                <label class="g-field">
                  <span class="g-label">{{ t.advisor.verifiedValueLabel }}</span>
                  <select v-if="enumOptions[state.patch.field]" v-model="state.patch.value" class="g-select">
                    <option v-for="(label, key) in enumOptions[state.patch.field]" :key="key" :value="key">{{ label }}</option>
                  </select>
                  <input v-else v-model="state.patch.value" class="g-input" type="number" step="any" required />
                  <span class="g-hint">
                    {{ ui.colUser }}: <strong>{{ fieldValue(state.patch.field, profile.fields[state.patch.field]?.user_reported_value) }}</strong>
                    · {{ ui.preserved }}
                  </span>
                </label>
                <label class="g-field">
                  <span class="g-label">{{ t.advisor.noteLabel }}</span>
                  <input v-model="state.patch.note" class="g-input" type="text" required :placeholder="t.advisor.notePlaceholder" />
                </label>
              </div>
              <footer class="g-sheet-foot">
                <button type="submit" class="g-btn g-btn--primary g-btn--block" :disabled="state.patch.busy || !state.patch.note.trim() || state.patch.value === ''">
                  <span v-if="state.patch.busy" class="g-spin" /><GIcon v-else name="shield-check" :size="15" />
                  {{ t.advisor.submitPatch }}
                </button>
              </footer>
            </form>

            <section class="g-sheet">
              <header class="g-sheet-head">
                <h3 class="g-sheet-title">{{ t.advisor.auditTrailHeading }}</h3>
                <span class="g-tag g-tag--mono">{{ notes.length }}</span>
              </header>
              <div class="g-sheet-body">
                <ol class="tl">
                  <li v-for="n in notes" :key="n.resulting_version" class="tl-item">
                    <span class="tl-ver">v{{ n.resulting_version }}</span>
                    <div class="tl-body">
                      <div class="tl-head">
                        <strong>{{ n.actor_name }}</strong>
                        <span class="tl-time">{{ when(n.timestamp) }}</span>
                      </div>
                      <div class="tl-fields">
                        <span v-for="f in n.fields_updated" :key="f" class="g-tag g-tag--info g-tag--mono">{{ f }}</span>
                      </div>
                      <p class="tl-note">{{ n.note }}</p>
                    </div>
                  </li>
                  <li class="tl-item tl-item--origin">
                    <span class="tl-ver">v1</span>
                    <div class="tl-body">
                      <div class="tl-head"><strong>{{ t.provenanceLabels.user_reported }}</strong></div>
                      <p v-if="!notes.length" class="tl-note">{{ fill(ui.noAudit, { next: profile.version + 1 }) }}</p>
                    </div>
                  </li>
                </ol>
              </div>
            </section>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.who {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.signin {
  overflow: hidden;
}

.signin-hero {
  display: flex;
  gap: 14px;
  padding: 22px 22px 18px;
  background:
    radial-gradient(120% 160% at 0% 0%, var(--g-violet-soft), transparent 55%),
    var(--g-inset);
  border-bottom: 1px solid var(--g-line);
}

.signin-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--g-violet);
  color: var(--g-on-accent);
  box-shadow: 0 10px 24px -12px var(--g-violet);
}

.signin-intro {
  margin-top: 4px;
  max-width: 68ch;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--g-ink-2);
}

.signin-roles {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  padding: 18px 22px 4px;
}

.role {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border: 0;
  border-radius: 12px;
  background: var(--g-sheet);
  box-shadow: inset 0 0 0 1px var(--g-line-2);
  text-align: left;
  cursor: pointer;
  transition: box-shadow 0.15s var(--g-ease);
}

.role:hover:not(:disabled) {
  box-shadow:
    inset 0 0 0 1px var(--g-accent),
    var(--g-shadow-sm);
}

.role-av {
  display: grid;
  place-items: center;
  flex: none;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: var(--g-violet-soft);
  color: var(--g-violet);
  font-weight: 700;
}

.role-av--alt {
  background: var(--g-accent-soft);
  color: var(--g-accent-ink);
  font-size: 12px;
}

.role-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.role-name {
  font-size: 13.5px;
  font-weight: 620;
  color: var(--g-ink);
}

.role-text code {
  font-size: 11px;
  color: var(--g-ink-3);
}

.signin-oidc {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px 22px 4px;
}

.signin-oidc .g-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.signin-oidc-row {
  display: flex;
  gap: 8px;
}

.signin-oidc-row .g-input {
  flex: 1;
}

.queue {
  overflow: hidden;
}

.q-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0;
  padding: 6px;
  list-style: none;
  max-height: calc(100dvh - var(--g-topbar-h) - 240px);
  overflow-y: auto;
}

.q-item {
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  padding: 10px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.q-item:hover {
  background: var(--g-hover);
}

.q-item[aria-selected="true"] {
  background: var(--g-accent-soft);
  box-shadow: inset 0 0 0 1px var(--g-accent-line);
}

.q-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.q-name {
  font-size: 13px;
  font-weight: 600;
  line-height: 1.35;
  color: var(--g-ink);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.q-meta {
  font-size: 11.5px;
  color: var(--g-ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.q-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.insp {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.insp-head {
  align-items: flex-start;
}

.insp-title {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.insp-tags,
.insp-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.insp-run {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  padding: 10px 18px;
  font-size: 12px;
  color: var(--g-ink-2);
}

.cmp tr.is-verified td {
  background: color-mix(in srgb, var(--g-accent-2) 5%, transparent);
}

.cmp td {
  vertical-align: top;
  font-size: 12.5px;
}

.cmp-field {
  max-width: 220px;
  font-weight: 560;
  color: var(--g-ink);
}

.cmp-eff {
  --dot: var(--g-accent);
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  font-weight: 650;
  color: var(--g-ink);
}

.cmp-eff::before {
  content: "";
  flex: none;
  width: 7px;
  height: 7px;
  border-radius: 2px;
  background: var(--dot);
  transform: translateY(-1px);
}

.cmp-eff[data-tone="ok"] {
  --dot: var(--g-ok);
}

.cmp-eff[data-tone="info"] {
  --dot: var(--g-accent-2);
}

.cmp-eff[data-tone="warn"] {
  --dot: var(--g-warn-bar);
}

.cmp-user {
  font-variant-numeric: tabular-nums;
}

.is-verified .cmp-user {
  color: var(--g-ink-3);
}

.cmp-lock {
  display: inline-grid;
  place-items: center;
  margin-left: 6px;
  width: 18px;
  height: 18px;
  border-radius: 5px;
  background: var(--g-inset-2);
  color: var(--g-ink-3);
  vertical-align: middle;
}

.cmp-adv {
  display: block;
  font-weight: 700;
  color: var(--g-accent-2);
  font-variant-numeric: tabular-nums;
}

.cmp-by {
  font-size: 11px;
  color: var(--g-ink-3);
}

.lower {
  align-items: start;
}

.vf {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.tl {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tl::before {
  content: "";
  position: absolute;
  top: 12px;
  bottom: 12px;
  left: 15px;
  border-left: 2px solid var(--g-line-2);
}

.tl-item {
  position: relative;
  display: flex;
  gap: 12px;
}

.tl-ver {
  position: relative;
  display: grid;
  place-items: center;
  flex: none;
  width: 32px;
  height: 24px;
  border-radius: 7px;
  background: var(--g-accent-2);
  color: var(--g-on-accent);
  font-family: var(--g-mono);
  font-size: 11px;
  font-weight: 700;
}

.tl-item--origin .tl-ver {
  background: var(--g-inset-2);
  color: var(--g-ink-2);
  box-shadow: inset 0 0 0 1px var(--g-line-2);
}

.tl-body {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
  padding-top: 3px;
}

.tl-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 10px;
  font-size: 13px;
  color: var(--g-ink);
}

.tl-time {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.tl-fields {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.tl-note {
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--g-ink-2);
}

@media (max-width: 1180px) {
  .q-list {
    max-height: 320px;
  }
}

@media (max-width: 640px) {
  .signin-roles {
    grid-template-columns: minmax(0, 1fr);
    padding: 16px 16px 4px;
  }

  .signin-hero,
  .signin-oidc {
    padding-left: 16px;
    padding-right: 16px;
  }

  .signin-oidc-row {
    flex-direction: column;
  }
}
</style>
