<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GenieChatPanel, GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { chatCategories, client, state, t, ui } from "../store.ts";

const labels = computed(() => ({ ...t.value.chatLabels, ...ui.value.chatExtra }));
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.chatTitle }}</h1>
        <p class="g-page-desc">{{ ui.chatDesc }}</p>
      </div>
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
    >
      <template #context>
        <label class="scope" :title="t.chat.permittingHint">
          <input v-model="state.includePermitting" class="g-switch" type="checkbox" :aria-label="t.chat.permittingToggle" />
          <span class="scope-text g-hide-xs">
            <GIcon name="layers" :size="13" />
            {{ state.includePermitting ? "transit + permitting" : "transit" }}
          </span>
        </label>
      </template>
    </GenieChatPanel>

    <p class="g-hint scope-note">
      <GIcon name="info" :size="13" />
      <span><strong>{{ ui.scope }}:</strong> {{ t.chat.permittingToggle }} — {{ t.chat.permittingHint }}</span>
    </p>
  </div>
</template>

<style scoped>
.scope {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 30px;
  padding: 0 10px;
  border-radius: 8px;
  background: var(--g-inset);
  box-shadow: inset 0 0 0 1px var(--g-line);
  cursor: pointer;
}

.scope-text {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-family: var(--g-mono);
  font-size: 11px;
  color: var(--g-ink-2);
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
