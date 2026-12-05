<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GenieChatPanel, GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import CatalogueSummary from "../components/CatalogueSummary.vue";
import { chatHeaders, client, state, t, ui } from "../store.ts";
import { fill } from "../ui-copy.ts";

const labels = computed(() => ({ ...t.value.chatLabels, ...ui.value.chatExtra }));
const headers = computed(() => chatHeaders());
const subtitle = computed(() =>
  state.profile ? fill(ui.value.chatContext, { id: state.profile.profile_id, version: state.profile.version }) : ui.value.chatContextNone,
);
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.chatTitle }}</h1>
        <p class="g-page-desc">{{ ui.chatDesc }}</p>
      </div>
    </div>

    <div class="g-split" style="--aside: 340px">
      <GenieChatPanel
        :client="client"
        :language="state.locale"
        :profile-id="state.profile?.profile_id"
        :extra-headers="headers"
        :placeholder="t.chat.placeholder"
        :suggested-prompts="t.chat.suggestedPrompts"
        :footer-note="t.chat.footerNote"
        :labels="labels"
        :title="ui.chatTitle"
        :subtitle="subtitle"
      >
        <template #context>
          <button type="button" class="g-btn g-btn--sm g-btn--ghost" :title="ui.catalogueOpen" @click="state.catalogueOpen = true">
            <GIcon name="layers" :size="14" /><span class="g-hide-sm">{{ ui.catalogueShort }}</span>
          </button>
        </template>
      </GenieChatPanel>
      <div class="g-sticky"><CatalogueSummary compact /></div>
    </div>
  </div>
</template>
