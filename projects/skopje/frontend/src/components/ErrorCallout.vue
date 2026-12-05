<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { roleName, state, ui } from "../store.ts";
import type { DecisionError } from "../types.ts";
import { fill } from "../ui-copy.ts";

const props = defineProps<{ error: DecisionError }>();

const root = ref<HTMLElement | null>(null);

const key = computed(() => (props.error.status && ui.value.errTitles[String(props.error.status)] ? String(props.error.status) : "generic"));
const title = computed(() =>
  key.value === "generic" && props.error.status ? `${ui.value.errTitles.generic} · HTTP ${props.error.status}` : ui.value.errTitles[key.value],
);
const tone = computed(() => (props.error.status === 409 || props.error.status === 422 ? "warn" : "danger"));

function rolesIn(text: string, label: RegExp): string[] {
  const list = label.exec(text)?.[1] ?? "";
  return [...list.matchAll(/'([a-z_]+)'/g)].map((m) => m[1] ?? "").filter(Boolean);
}

// The server explains 403 and 415 in Python-flavoured English meant for logs; staff get the localized version first.
const summary = computed(() => {
  if (props.error.status === 403) {
    const need = rolesIn(props.error.message, /Only roles \[([^\]]*)\]/);
    const have = rolesIn(props.error.message, /caller roles: \[([^\]]*)\]/);
    return fill(ui.value.err403Body, {
      need: (need.length ? need : ["cadastre_approver"]).map(roleName).join(" / "),
      have: (have.length ? have : [state.role]).map(roleName).join(" / "),
    });
  }
  if (props.error.status === 415) return ui.value.errHints["415"] ?? props.error.message;
  return props.error.message;
});
const technical = computed(() => (summary.value === props.error.message ? "" : props.error.message));
const hint = computed(() => (key.value === "415" ? "" : ui.value.errHints[key.value]));

function reveal() {
  void nextTick(() => root.value?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
}

onMounted(reveal);
watch(() => props.error, reveal);
</script>

<template>
  <div ref="root" class="g-callout err" :class="`g-callout--${tone}`" role="alert">
    <span class="g-callout-icon"><GIcon :name="error.status === 403 ? 'lock' : error.status === 409 ? 'history' : 'alert'" :size="16" /></span>
    <div class="g-callout-body">
      <div class="g-callout-title">{{ title }}</div>
      <code v-if="error.code" class="err-code">{{ error.code }}</code>
      <p class="err-msg">{{ summary }}</p>
      <p v-if="hint" class="err-hint">{{ hint }}</p>
      <details v-if="technical" class="err-tech">
        <summary>{{ ui.techDetail }}</summary>
        <p>{{ technical }}</p>
      </details>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.err {
  scroll-margin: calc(var(--g-topbar-h, 56px) + 16px) 0 16px;
}

.err-code {
  display: inline-block;
  max-width: 100%;
  margin-top: 4px;
  padding: 1px 6px;
  border-radius: 5px;
  background: color-mix(in srgb, var(--g-sheet) 72%, transparent);
  box-shadow: inset 0 0 0 1px var(--g-line);
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.02em;
  overflow-wrap: anywhere;
}

.err-msg {
  margin-top: 5px;
  font-size: 12.5px;
  line-height: 1.5;
  overflow-wrap: break-word;
}

.err-hint {
  margin-top: 6px;
  font-size: 12.5px;
  font-weight: 560;
}

.err-tech {
  margin-top: 6px;
  font-size: 11.5px;
}

.err-tech summary {
  width: fit-content;
  font-weight: 600;
  opacity: 0.8;
  cursor: pointer;
}

.err-tech p {
  margin-top: 4px;
  line-height: 1.45;
  opacity: 0.85;
  overflow-wrap: break-word;
}
</style>
