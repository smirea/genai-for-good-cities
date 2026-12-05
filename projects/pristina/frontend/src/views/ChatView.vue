<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GenieChatPanel, GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { chatCategories, client, state, t, ui } from "../store.ts";

const labels = computed(() => ({ ...t.value.chatLabels, ...ui.value.chatExtra }));
const scopeState = computed(() => (state.includePermitting ? ui.value.scopeBoth : ui.value.scopeTransit));
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.chatTitle }}</h1>
        <p class="g-page-desc">{{ ui.chatDesc }}</p>
      </div>
      <label class="scope" :title="t.chat.permittingHint">
        <input v-model="state.includePermitting" class="g-switch" type="checkbox" />
        <span class="scope-label">{{ ui.permitToggle }}</span>
        <span class="g-tag" :class="state.includePermitting ? 'g-tag--accent' : 'g-tag--outline'">
          <GIcon name="layers" :size="12" />{{ scopeState }}
        </span>
      </label>
    </div>

    <GenieChatPanel
      :client="client"
      :language="state.locale"
      :category-labels="chatCategories"
      :placeholder="t.chat.placeholder"
      :suggested-prompts="t.chat.suggestedPrompts"
      :footer-note="t.footnote"
      :labels="labels"
      :title="ui.chatTitle"
      :subtitle="state.includePermitting ? t.chat.scopeWithPermitting : t.chat.scopeTransitOnly"
    />

    <p class="g-hint scope-note">
      <GIcon name="info" :size="13" />
      <span>{{ t.chat.permittingHint }}</span>
    </p>
  </div>
</template>

<style scoped>
.scope {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 10px;
  min-height: 36px;
  padding: 6px 12px;
  border-radius: 10px;
  background: var(--g-surface);
  box-shadow: inset 0 0 0 1px var(--g-line);
  cursor: pointer;
}

.scope-label {
  font-size: 13px;
  font-weight: 560;
  color: var(--g-ink);
}

.scope-note {
  display: flex;
  gap: 6px;
  align-items: flex-start;
}

.scope-note .g-icon {
  margin-top: 2px;
}
</style>
