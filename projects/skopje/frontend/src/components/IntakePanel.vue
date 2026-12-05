<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed, ref } from "vue";
import { extractAndMatch, loadSample, runCadSample, setFile, state, t, ui } from "../store.ts";
import type { SampleKind } from "../types.ts";
import ErrorCallout from "./ErrorCallout.vue";

const dragging = ref(false);
const fileInput = ref<HTMLInputElement | null>(null);

const intake = computed(() => state.intake);
const canSubmit = computed(() => !intake.value.busy && (!!intake.value.text.trim() || !!intake.value.file));

const textSamples: Array<{ id: SampleKind; icon: string }> = [
  { id: "ambiguous", icon: "diff" },
  { id: "albanian", icon: "globe" },
  { id: "ocr", icon: "eye" },
];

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

    <div class="g-sheet-body g-stack" style="--gap: 12px">
      <div>
        <div class="g-eyebrow">{{ ui.samplesLabel }}</div>
        <div class="samples">
          <button
            v-for="s in textSamples"
            :key="s.id"
            type="button"
            class="g-chip"
            :aria-pressed="intake.sample === s.id"
            :disabled="intake.busy"
            @click="loadSample(s.id)"
          >
            <GIcon :name="s.icon" :size="13" />{{ ui.samples[s.id] }}
          </button>
          <button type="button" class="g-chip" :aria-pressed="intake.sample === 'dxf'" :disabled="intake.busy" @click="runCadSample('dxf')">
            <GIcon name="layers" :size="13" />{{ ui.samples.dxf }}
          </button>
          <button type="button" class="g-chip chip-block" :aria-pressed="intake.sample === 'dwg'" :disabled="intake.busy" @click="runCadSample('dwg')">
            <GIcon name="x" :size="13" />{{ ui.samples.dwg }}
          </button>
        </div>
      </div>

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
          <GIcon name="eye" :size="12" />OCR · confidence {{ intake.ocr }}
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
      <button type="button" class="g-btn g-btn--primary g-btn--block" :disabled="!canSubmit" @click="extractAndMatch">
        <span v-if="intake.busy" class="g-spin" /><GIcon v-else name="wand" :size="15" />
        {{ intake.busy ? ui.extracting : t.review.extractAndMatchBtn }}
      </button>
    </footer>
  </section>
</template>

<style scoped>
.samples {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 7px;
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
  color: #a2620d;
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
