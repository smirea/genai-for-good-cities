<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed, ref } from "vue";
import { extractAndMatch, loadSample, runCadSample, setFile, state, t, ui } from "../store.ts";
import type { SampleKind } from "../types.ts";
import { fill } from "../ui-copy.ts";
import ErrorCallout from "./ErrorCallout.vue";

const dragging = ref(false);
const formOpen = ref(false);
const fileInput = ref<HTMLInputElement | null>(null);

const intake = computed(() => state.intake);
const canSubmit = computed(() => !intake.value.busy && (!!intake.value.text.trim() || !!intake.value.file));

const textSamples: Array<{ id: SampleKind; icon: string }> = [
  { id: "ambiguous", icon: "diff" },
  { id: "albanian", icon: "globe" },
  { id: "ocr", icon: "eye" },
];

function fillSample(kind: SampleKind) {
  loadSample(kind);
  formOpen.value = true;
}

async function submit() {
  await extractAndMatch();
  if (!state.intake.error) formOpen.value = false;
}

function onPick(e: Event) {
  setFile((e.target as HTMLInputElement).files?.[0] ?? null);
}

function onDrop(e: DragEvent) {
  dragging.value = false;
  const file = e.dataTransfer?.files?.[0];
  if (file) setFile(file);
}

function clearFile() {
  setFile(null);
  if (fileInput.value) fileInput.value.value = "";
}

function sizeLabel(bytes: number) {
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
</script>

<template>
  <section class="g-sheet intake">
    <header class="g-sheet-head">
      <div>
        <h2 class="g-sheet-title">{{ ui.intakeTitle }}</h2>
        <p class="g-sheet-sub"><GIcon name="lock" :size="12" />{{ ui.intakeSub }}</p>
      </div>
    </header>

    <div class="g-sheet-body intake-samples">
      <div class="sample-group">
        <div class="g-eyebrow"><GIcon name="file" :size="11" />{{ ui.samplesFill }}</div>
        <div class="samples">
          <button
            v-for="s in textSamples"
            :key="s.id"
            type="button"
            class="g-chip"
            :aria-pressed="intake.sample === s.id"
            :disabled="intake.busy"
            @click="fillSample(s.id)"
          >
            <GIcon :name="s.icon" :size="13" />{{ ui.samples[s.id] }}
          </button>
        </div>
      </div>
      <div class="sample-group">
        <div class="g-eyebrow"><GIcon name="bolt" :size="11" />{{ ui.samplesRun }}</div>
        <div class="samples">
          <button type="button" class="g-chip chip-run" :aria-pressed="intake.sample === 'dxf'" :disabled="intake.busy" @click="runCadSample('dxf')">
            <span v-if="intake.busy && intake.sample === 'dxf'" class="g-spin" /><GIcon v-else name="bolt" :size="13" />{{ ui.samples.dxf }}
          </button>
          <button type="button" class="g-chip chip-run chip-block" :aria-pressed="intake.sample === 'dwg'" :disabled="intake.busy" @click="runCadSample('dwg')">
            <span v-if="intake.busy && intake.sample === 'dwg'" class="g-spin" /><GIcon v-else name="bolt" :size="13" />{{ ui.samples.dwg }}
          </button>
        </div>
      </div>
      <ErrorCallout v-if="intake.error && !formOpen" :error="intake.error" />
    </div>

    <button type="button" class="form-toggle" :aria-expanded="formOpen" aria-controls="intake-form" @click="formOpen = !formOpen">
      <GIcon name="upload" :size="14" />
      <span>{{ ui.manualEntry }}</span>
      <GIcon :name="formOpen ? 'chevron-up' : 'chevron-down'" :size="14" class="form-chev" />
    </button>

    <div v-show="formOpen" id="intake-form" class="intake-form">
      <div class="g-sheet-body g-stack" style="--gap: 12px">
        <div class="g-grid-2 tight">
          <label class="g-field">
            <span class="g-label">{{ t.review.permitNoLabel }}</span>
            <input v-model="state.intake.permitNo" class="g-input g-input--mono" placeholder="SKP-2026-001" autocomplete="off" />
          </label>
          <label class="g-field">
            <span class="g-label">{{ t.review.authorityLabel }}</span>
            <input v-model="state.intake.authority" class="g-input" autocomplete="off" />
          </label>
        </div>

        <label class="g-field">
          <span class="g-label">{{ t.review.textLabel }}</span>
          <textarea v-model="state.intake.text" class="g-textarea" rows="4" :disabled="!!intake.file" />
          <span v-if="intake.method === 'ocr'" class="g-hint ocr-hint">
            <GIcon name="eye" :size="12" />{{ fill(ui.ocrConfidence, { c: intake.ocr ?? "—" }) }}
          </span>
        </label>

        <div
          class="drop"
          :class="{ 'is-drag': dragging, 'has-file': intake.file }"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="onDrop"
        >
          <template v-if="intake.file">
            <span class="drop-icon"><GIcon name="file" :size="18" /></span>
            <span class="drop-text">
              <strong class="g-truncate">{{ intake.file.name }}</strong>
              <span class="g-mono">{{ sizeLabel(intake.file.size) }}</span>
            </span>
            <button type="button" class="g-btn g-btn--ghost g-btn--icon g-btn--sm" :title="ui.clearFile" :aria-label="ui.clearFile" @click="clearFile">
              <GIcon name="x" :size="14" />
            </button>
          </template>
          <label v-else class="drop-label">
            <input
              ref="fileInput"
              type="file"
              class="g-sr-only"
              accept=".pdf,.docx,.xlsx,.dxf,.csv,.geojson,.txt,.dwg"
              @change="onPick"
            />
            <span class="drop-icon"><GIcon name="upload" :size="18" /></span>
            <span class="drop-text">
              <strong>{{ ui.dropTitle }}</strong>
              <span>{{ ui.dropSub }}</span>
            </span>
          </label>
        </div>
        <p class="g-hint dwg"><GIcon name="info" :size="12" />{{ t.review.dwgNotice }}</p>

        <ErrorCallout v-if="intake.error" :error="intake.error" />
      </div>

      <footer class="g-sheet-foot">
        <button type="button" class="g-btn g-btn--primary g-btn--block" :disabled="!canSubmit" @click="submit">
          <span v-if="intake.busy" class="g-spin" /><GIcon v-else name="wand" :size="15" />
          {{ intake.busy ? ui.extracting : t.review.extractAndMatchBtn }}
        </button>
      </footer>
    </div>
  </section>
</template>

<style scoped>
.intake-samples {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.sample-group .g-eyebrow {
  display: flex;
  align-items: center;
  gap: 5px;
}

.samples {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 7px;
}

.chip-run {
  border-style: dashed;
  border-color: var(--g-accent-line);
  color: var(--g-accent-ink);
}

.chip-run :deep(.g-icon) {
  color: var(--g-warn);
}

.form-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 11px 18px;
  border: 0;
  border-top: 1px solid var(--g-line);
  background: var(--g-inset);
  color: var(--g-ink-2);
  font-size: 13px;
  font-weight: 620;
  text-align: left;
  cursor: pointer;
}

.form-toggle:hover {
  color: var(--g-ink);
}

.form-toggle[aria-expanded="true"] {
  border-bottom: 1px solid var(--g-line);
  background: var(--g-sheet);
}

.form-chev {
  margin-left: auto;
}

.chip-block[aria-pressed="true"] {
  background: var(--g-danger-soft);
  border-color: var(--g-danger-line);
  color: var(--g-danger);
}

.tight {
  gap: 10px;
}

.ocr-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--g-warn);
  font-weight: 600;
}

.drop {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 58px;
  padding: 10px 12px;
  border: 1.5px dashed var(--g-line-3);
  border-radius: 12px;
  background: var(--g-inset);
  transition:
    border-color 0.15s,
    background 0.15s;
}

.drop.is-drag {
  border-color: var(--g-accent);
  background: var(--g-accent-soft);
}

.drop.has-file {
  border-style: solid;
  border-color: var(--g-accent-line);
  background: var(--g-accent-soft);
}

.drop-label {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 10px;
  min-width: 0;
  cursor: pointer;
}

.drop-label:focus-within {
  outline: 2px solid var(--g-accent);
  outline-offset: 4px;
  border-radius: 8px;
}

.drop-icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--g-sheet);
  box-shadow: inset 0 0 0 1px var(--g-line);
  color: var(--g-accent);
}

.drop-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  font-size: 12px;
  color: var(--g-ink-3);
}

.drop-text strong {
  font-size: 13px;
  font-weight: 620;
  color: var(--g-ink);
}

.dwg {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: -4px;
}

.dwg :deep(.g-icon) {
  flex: none;
  margin-top: 2px;
}
</style>
