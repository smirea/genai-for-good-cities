<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { ui } from "../store.ts";
import type { DecisionError } from "../types.ts";

const props = defineProps<{ error: DecisionError }>();

const key = computed(() => (props.error.status && ui.value.errTitles[String(props.error.status)] ? String(props.error.status) : "generic"));
const title = computed(() =>
  key.value === "generic" && props.error.status ? `${ui.value.errTitles.generic} · HTTP ${props.error.status}` : ui.value.errTitles[key.value],
);
const tone = computed(() => (props.error.status === 409 || props.error.status === 422 ? "warn" : "danger"));
</script>

<template>
  <div class="g-callout err" :class="`g-callout--${tone}`" role="alert">
    <span class="g-callout-icon"><GIcon :name="error.status === 403 ? 'lock' : error.status === 409 ? 'history' : 'alert'" :size="16" /></span>
    <div class="g-callout-body">
      <div class="g-callout-title">
        {{ title }}
        <code v-if="error.code" class="err-code">{{ error.code }}</code>
      </div>
      <p class="err-msg">{{ error.message }}</p>
      <p v-if="ui.errHints[key]" class="err-hint">{{ ui.errHints[key] }}</p>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.err-code {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 5px;
  background: rgba(255, 255, 255, 0.6);
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.02em;
  word-break: break-all;
}

.err-msg {
  margin-top: 3px;
  font-size: 12.5px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.err-hint {
  margin-top: 6px;
  font-size: 12.5px;
  font-weight: 560;
}
</style>
