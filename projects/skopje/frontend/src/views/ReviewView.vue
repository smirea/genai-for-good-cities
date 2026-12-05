<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { EmptyState } from "@genai-cities/genie-ui";
import { nextTick, ref } from "vue";
import IntakePanel from "../components/IntakePanel.vue";
import ProposalInspector from "../components/ProposalInspector.vue";
import ProposalQueue from "../components/ProposalQueue.vue";
import { selectedProposal, ui } from "../store.ts";

const detail = ref<HTMLElement | null>(null);
const queue = ref<HTMLElement | null>(null);

function isNarrow() {
  return window.matchMedia("(max-width: 1180px)").matches;
}

async function revealDetail() {
  if (!isNarrow()) return;
  await nextTick();
  detail.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}

function revealQueue() {
  queue.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.reviewTitle }}</h1>
        <p class="g-page-desc">{{ ui.reviewDesc }}</p>
      </div>
    </div>

    <div class="g-split g-split--left" style="--aside: 380px">
      <div class="g-stack review-side">
        <IntakePanel />
        <div ref="queue" class="anchor"><ProposalQueue @picked="revealDetail" /></div>
      </div>
      <div ref="detail" class="anchor">
        <ProposalInspector v-if="selectedProposal" :proposal="selectedProposal" @back="revealQueue" />
        <div v-else class="g-sheet">
          <EmptyState icon="inbox" :title="ui.inspectorEmptyTitle" :body="ui.inspectorEmptyBody" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.anchor {
  scroll-margin-top: calc(var(--g-topbar-h) + 72px);
  min-width: 0;
}
</style>
