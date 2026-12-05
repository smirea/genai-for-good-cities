<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed, nextTick, ref, watch } from "vue";
import PersonaStrip from "../components/PersonaStrip.vue";
import ProfileStatus from "../components/ProfileStatus.vue";
import ProvenanceTable from "../components/ProvenanceTable.vue";
import { applyIntake, DISTRICTS, districtName, fieldLabel, state, submitProfile, t, toggleComfort, ui } from "../store.ts";
import type { Track } from "../types.ts";

const TRACKS: Array<{ id: Track; icon: string }> = [
  { id: "residential_hoa", icon: "building" },
  { id: "sme_premises", icon: "battery" },
  { id: "municipal_building", icon: "users" },
];

const isSme = computed(() => state.form.track === "sme_premises");
const errorEl = ref<HTMLElement | null>(null);

watch(
  () => state.formError,
  async (err) => {
    if (!err) return;
    await nextTick();
    errorEl.value?.scrollIntoView({ behavior: "smooth", block: "center" });
  },
);
const busy = computed(() => state.creating || state.running);

function parsed(key: string): boolean {
  return state.intakeResult?.fields.includes(key) ?? false;
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.profileTitle }}</h1>
        <p class="g-page-desc">{{ ui.profileDesc }}</p>
      </div>
    </div>

    <PersonaStrip />

    <div class="g-split" style="--aside: 348px">
      <form class="g-sheet pf" @submit.prevent="submitProfile(true)">
        <div class="intake">
          <div class="intake-head">
            <span class="intake-icon"><GIcon name="wand" :size="16" /></span>
            <div>
              <div class="intake-title">{{ ui.intakeTitle }}</div>
              <div class="g-hint">{{ ui.intakeHint }}</div>
            </div>
          </div>
          <div class="intake-row">
            <textarea
              v-model="state.intakeText"
              class="g-textarea intake-input"
              rows="2"
              :placeholder="t.profile.intakePlaceholder"
              :aria-label="t.profile.intakeLabel"
              @keydown.enter.exact.prevent="applyIntake"
            />
            <button type="button" class="g-btn g-btn--dark" :disabled="state.intakeBusy || !state.intakeText.trim()" @click="applyIntake">
              <span v-if="state.intakeBusy" class="g-spin" /><GIcon v-else name="spark" :size="15" />
              {{ t.profile.intakeBtn }}
            </button>
          </div>
          <div v-if="state.intakeResult" class="intake-result" role="status">
            <span class="g-tag g-tag--ok"><GIcon name="check" :size="12" />{{ state.intakeResult.fields.length }}</span>
            <span v-for="f in state.intakeResult.fields" :key="f" class="g-tag g-tag--wrap">{{ fieldLabel(f) }}</span>
            <span v-for="(reason, f) in state.intakeResult.rejected" :key="f" class="g-tag g-tag--danger g-tag--wrap" :title="reason">
              {{ t.profile.intakeRejectedPrefix }} {{ fieldLabel(String(f)) }}
            </span>
          </div>
        </div>

        <fieldset class="g-sheet-section pf-sec">
          <legend class="g-eyebrow">{{ t.profile.trackLabel }}</legend>
          <div class="tracks" role="radiogroup" :aria-label="t.profile.trackLabel">
            <label v-for="tr in TRACKS" :key="tr.id" class="track" :class="{ 'is-on': state.form.track === tr.id, 'is-parsed': parsed('track') && state.form.track === tr.id }">
              <input v-model="state.form.track" type="radio" name="track" :value="tr.id" class="g-sr-only" />
              <span class="track-icon"><GIcon :name="tr.icon" :size="17" /></span>
              <span class="track-text">
                <span class="track-label">{{ ui.trackOptions[tr.id]?.label }}</span>
                <span class="track-sub">{{ ui.trackOptions[tr.id]?.sub }}</span>
              </span>
              <span class="track-check"><GIcon name="check" :size="12" /></span>
            </label>
          </div>
        </fieldset>

        <fieldset class="g-sheet-section pf-sec">
          <legend class="g-eyebrow">{{ ui.sectionBuilding }}</legend>
          <div class="pf-grid">
            <label class="g-field" :class="{ 'is-parsed': parsed('legal_form') }">
              <span class="g-label">{{ t.profile.legalFormLabel }}</span>
              <select v-model="state.form.legal_form" class="g-select">
                <option :value="null">{{ ui.selectPlaceholder }}</option>
                <option v-for="(label, key) in ui.legalFormOptions" :key="key" :value="key">{{ label }}</option>
              </select>
            </label>
            <label class="g-field" :class="{ 'is-parsed': parsed('building_type') }">
              <span class="g-label">{{ t.profile.buildingTypeLabel }}</span>
              <select v-model="state.form.building_type" class="g-select">
                <option :value="null">{{ ui.selectPlaceholder }}</option>
                <option v-for="(label, key) in ui.buildingTypeOptions" :key="key" :value="key">{{ label }}</option>
              </select>
            </label>
            <label class="g-field pf-wide" :class="{ 'is-error': state.formError?.field === 'district' }">
              <span class="g-label">{{ t.profile.districtLabel }}</span>
              <select v-model="state.form.district" class="g-select" aria-describedby="district-hint">
                <option :value="null">{{ ui.selectPlaceholder }}</option>
                <option v-for="d in DISTRICTS" :key="d.value" :value="d.value">{{ districtName(d.value) }}</option>
              </select>
              <span id="district-hint" class="g-hint pf-hint"><GIcon name="lock" :size="11" />{{ ui.districtHint }}</span>
            </label>
            <label class="g-field" :class="{ 'is-parsed': parsed('construction_year') }">
              <span class="g-label">{{ t.profile.yearLabel }}</span>
              <input v-model.number="state.form.construction_year" class="g-input" type="number" min="1850" max="2030" :placeholder="ui.placeholders.construction_year" />
            </label>
            <label class="g-field" :class="{ 'is-parsed': parsed('floors') }">
              <span class="g-label">{{ t.profile.floorsLabel }}</span>
              <input v-model.number="state.form.floors" class="g-input" type="number" min="1" max="60" :placeholder="ui.placeholders.floors" />
            </label>
            <label class="g-field" :class="{ 'is-parsed': parsed('floor_area_m2') }">
              <span class="g-label">{{ t.profile.areaLabel }}</span>
              <input v-model.number="state.form.floor_area_m2" class="g-input" type="number" min="10" step="10" :placeholder="ui.placeholders.floor_area_m2" />
            </label>
          </div>
        </fieldset>

        <fieldset class="g-sheet-section pf-sec">
          <legend class="g-eyebrow">{{ ui.sectionEnergy }}</legend>
          <div class="pf-grid">
            <label class="g-field" :class="{ 'is-parsed': parsed('heating_system') }">
              <span class="g-label">{{ t.profile.heatingLabel }}</span>
              <select v-model="state.form.heating_system" class="g-select">
                <option :value="null">{{ ui.selectPlaceholder }}</option>
                <option v-for="(label, key) in ui.heatingOptions" :key="key" :value="key">{{ label }}</option>
              </select>
            </label>
            <label v-if="!isSme" class="g-field" :class="{ 'is-parsed': parsed('annual_heating_gcal') }">
              <span class="g-label">{{ t.profile.gcalLabel }}</span>
              <input v-model.number="state.form.annual_heating_gcal" class="g-input" type="number" min="0" step="1" :placeholder="ui.placeholders.annual_heating_gcal" />
            </label>
            <label class="g-field" :class="{ 'is-parsed': parsed('annual_gas_m3') }">
              <span class="g-label">{{ t.profile.gasLabel }}</span>
              <input v-model.number="state.form.annual_gas_m3" class="g-input" type="number" min="0" step="10" :placeholder="ui.placeholders.annual_gas_m3" />
            </label>
            <label class="g-field">
              <span class="g-label">{{ t.profile.elecLabel }}</span>
              <input v-model.number="state.form.annual_electricity_kwh" class="g-input" type="number" min="0" step="100" :placeholder="ui.placeholders.annual_electricity_kwh" />
            </label>
            <label class="g-field">
              <span class="g-label">{{ t.profile.seasonDaysLabel }}</span>
              <input v-model.number="state.form.heating_season_days_observed" class="g-input" type="number" min="30" max="240" :placeholder="ui.placeholders.heating_season_days_observed" />
            </label>
          </div>
          <div v-if="!isSme" class="switches">
            <label class="sw" :class="{ 'is-parsed': parsed('has_building_itp') }">
              <input v-model="state.form.has_building_itp" type="checkbox" class="g-switch" />
              <span>{{ t.profile.hasItpLabel }}</span>
            </label>
            <label class="sw">
              <input v-model="state.form.connected_to_municipal_ctp" type="checkbox" class="g-switch" />
              <span>{{ t.profile.connectedCtpLabel }}</span>
            </label>
          </div>
        </fieldset>

        <fieldset v-if="isSme" class="g-sheet-section pf-sec">
          <legend class="g-eyebrow">{{ ui.sectionResilience }}</legend>
          <p class="g-hint sec-hint"><GIcon name="lock" :size="12" /> {{ ui.sectionResilienceHint }}</p>
          <div class="pf-grid pf-grid--3">
            <label class="g-field" :class="{ 'is-parsed': parsed('critical_load_kw') }">
              <span class="g-label">{{ t.profile.criticalKwLabel }}</span>
              <input v-model.number="state.form.critical_load_kw" class="g-input" type="number" min="0" step="0.5" :placeholder="ui.placeholders.critical_load_kw" />
            </label>
            <label class="g-field" :class="{ 'is-parsed': parsed('outage_hours_per_day') }">
              <span class="g-label">{{ t.profile.outageHoursLabel }}</span>
              <input v-model.number="state.form.outage_hours_per_day" class="g-input" type="number" min="0" max="24" step="0.5" :placeholder="ui.placeholders.outage_hours_per_day" />
            </label>
            <label class="g-field" :class="{ 'is-parsed': parsed('diesel_generator_litres_per_month') }">
              <span class="g-label">{{ t.profile.dieselLitresLabel }}</span>
              <input v-model.number="state.form.diesel_generator_litres_per_month" class="g-input" type="number" min="0" step="10" :placeholder="ui.placeholders.diesel_generator_litres_per_month" />
            </label>
          </div>
          <label class="guard" :class="{ 'is-error': state.formError?.field === 'include_industrial_process_audit' }">
            <input v-model="state.form.include_industrial_process_audit" type="checkbox" class="g-switch" />
            <span>
              <strong>{{ ui.scopeGuard }}</strong>
              {{ t.profile.smeProcessGuardLabel }}
            </span>
          </label>
        </fieldset>

        <fieldset class="g-sheet-section pf-sec">
          <legend class="g-eyebrow">{{ ui.sectionComfort }}</legend>
          <div class="comfort">
            <button
              v-for="(label, key) in t.comfortOptions"
              :key="key"
              type="button"
              class="g-chip"
              :aria-pressed="state.form.comfort_concerns.includes(key)"
              @click="toggleComfort(key)"
            >
              <GIcon :name="state.form.comfort_concerns.includes(key) ? 'check' : 'plus'" :size="13" />
              <span>{{ label }}</span>
            </button>
          </div>
        </fieldset>

        <div v-if="state.formError" ref="errorEl" class="g-sheet-section">
          <div class="g-callout g-callout--danger" role="alert">
            <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
            <div class="g-callout-body">
              <div class="g-callout-title">
                {{ state.formError.title }}
                <span v-if="state.formError.status" class="g-tag g-tag--danger g-tag--mono err-code">HTTP {{ state.formError.status }}</span>
              </div>
              {{ state.formError.message }}
            </div>
          </div>
        </div>

        <footer class="g-sheet-foot pf-foot">
          <button type="submit" class="g-btn g-btn--primary g-btn--lg" :disabled="busy">
            <span v-if="busy" class="g-spin" /><GIcon v-else name="bolt" :size="16" />
            {{ t.profile.createAndRunBtn }}
          </button>
          <button type="button" class="g-btn g-btn--ghost" :disabled="busy" @click="submitProfile(false)">
            {{ t.profile.createBtn }}
          </button>
          <span v-if="state.profile" class="pf-foot-meta g-mono">{{ state.profile.profile_id }} · v{{ state.profile.version }}</span>
        </footer>
      </form>

      <div class="g-sticky"><ProfileStatus /></div>
    </div>

    <ProvenanceTable />
    <p v-if="state.profile && state.profile.missing_fields.length" class="g-hint">
      {{ t.profile.missingFieldsLabel }}: {{ state.profile.missing_fields.map(fieldLabel).join(", ") }}
    </p>
  </div>
</template>

<style scoped>
.pf {
  overflow: hidden;
}

.intake {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px 18px;
  background:
    radial-gradient(120% 140% at 0% 0%, color-mix(in srgb, var(--g-accent) 9%, transparent), transparent 60%),
    var(--g-inset);
  border-bottom: 1px solid var(--g-line);
}

.intake-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.intake-icon {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--g-accent);
  color: var(--g-on-accent, #fff);
  box-shadow: 0 6px 16px -8px var(--g-accent);
}

.intake-title {
  font-size: 14px;
  font-weight: 650;
  color: var(--g-ink);
}

.intake-row {
  display: flex;
  align-items: stretch;
  gap: 8px;
}

.intake-input {
  flex: 1;
  min-height: 44px;
  resize: vertical;
  background: var(--g-sheet);
}

.intake-row .g-btn {
  align-self: flex-end;
  height: 40px;
}

.intake-result {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.pf-sec {
  margin: 0;
  border: 0;
  border-top: 1px solid var(--g-line);
  min-width: 0;
}

.intake + .pf-sec {
  border-top: 0;
}

.pf-sec legend {
  float: left;
  width: 100%;
  margin-bottom: 12px;
  padding: 0;
}

.pf-sec legend + * {
  clear: both;
}

.pf-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.pf-grid--3 {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.pf-wide {
  grid-column: span 1;
}

.pf-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.is-error .g-input,
.is-error .g-select {
  border-color: var(--g-danger);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--g-danger) 14%, transparent);
}

.guard.is-error {
  box-shadow:
    inset 0 0 0 1.5px var(--g-danger),
    0 0 0 3px color-mix(in srgb, var(--g-danger) 14%, transparent);
}

.err-code {
  margin-left: 6px;
  vertical-align: 1px;
}

.is-parsed .g-input,
.is-parsed .g-select {
  border-color: var(--g-accent-line);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--g-accent) 14%, transparent);
}

.tracks {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.track {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 12px;
  border-radius: 11px;
  background: var(--g-sheet);
  box-shadow: inset 0 0 0 1px var(--g-line-2);
  cursor: pointer;
  transition:
    box-shadow 0.15s var(--g-ease),
    background 0.15s var(--g-ease);
}

.track:hover {
  background: var(--g-inset);
}

.track.is-on {
  background: var(--g-accent-soft);
  box-shadow: inset 0 0 0 1.5px var(--g-accent);
}

.track:has(input:focus-visible) {
  box-shadow:
    inset 0 0 0 1.5px var(--g-accent),
    var(--g-ring);
}

.track-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--g-inset-2);
  color: var(--g-ink-2);
}

.track.is-on .track-icon {
  background: var(--g-accent);
  color: var(--g-on-accent);
}

.track-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.track-label {
  font-size: 13px;
  font-weight: 620;
  color: var(--g-ink);
}

.track-sub {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.track-check {
  position: absolute;
  top: 8px;
  right: 8px;
  display: none;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--g-accent);
  color: var(--g-on-accent);
}

.track.is-on .track-check {
  display: grid;
}

.switches {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 24px;
  margin-top: 16px;
}

.sw,
.guard {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 13px;
  line-height: 1.4;
  color: var(--g-ink-2);
  cursor: pointer;
}

.sw .g-switch,
.guard .g-switch {
  margin-top: 1px;
}

.guard {
  margin-top: 14px;
  padding: 11px 12px;
  border-radius: 10px;
  background: var(--g-warn-soft);
  box-shadow: inset 0 0 0 1px var(--g-warn-line);
}

.guard strong {
  display: block;
  font-size: 12px;
  color: var(--g-warn);
}

.sec-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: -4px 0 12px;
}

.comfort {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.pf-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.pf-foot-meta {
  margin-left: auto;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

@media (max-width: 1380px) {
  .pf-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .pf-wide {
    grid-column: 1 / -1;
  }
}

@media (max-width: 860px) {
  .tracks {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .pf-grid,
  .pf-grid--3 {
    grid-template-columns: minmax(0, 1fr);
  }

  .intake-row {
    flex-direction: column;
  }

  .intake-row .g-btn {
    align-self: stretch;
  }

  .pf-foot .g-btn {
    flex: 1 1 100%;
  }

  .pf-foot-meta {
    margin-left: 0;
  }
}
</style>
