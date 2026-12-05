<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { AppShell, GIcon, GovernanceNotice, SegmentedControl, SlideOver, ToastStack } from "@genai-cities/genie-ui";
import { computed, onMounted, ref } from "vue";
import Emblem from "./components/Emblem.vue";
import type { PristinaLocale } from "./locales.ts";
import {
  downloadFlagBrief,
  downloadRoutePacket,
  initStore,
  isPlanner,
  selectedFlag,
  signInAs,
  signInWithBearer,
  state,
  t,
  toaster,
  ui,
} from "./store.ts";
import type { Role } from "./types.ts";
import ChatView from "./views/ChatView.vue";
import CorridorsView from "./views/CorridorsView.vue";
import FeedbackView from "./views/FeedbackView.vue";
import FlagsView from "./views/FlagsView.vue";

const VIEWS = { corridors: CorridorsView, flags: FlagsView, chat: ChatView, feedback: FeedbackView };

const bearer = ref("");

const nav = computed(() => [
  { id: "corridors", label: ui.value.nav.corridors, short: ui.value.navShort.corridors, icon: "map" },
  {
    id: "flags",
    label: ui.value.nav.flags,
    short: ui.value.navShort.flags,
    icon: "flag",
    badge: state.flags.filter((f) => !f.disposition).length || null,
    badgeTone: "accent" as const,
  },
  { id: "chat", label: ui.value.nav.chat, short: ui.value.navShort.chat, icon: "chat" },
  { id: "feedback", label: ui.value.nav.feedback, short: ui.value.navShort.feedback, icon: "users" },
]);

const languages = [
  { code: "en", label: "EN", title: "English" },
  { code: "sq", label: "SQ", title: "Shqip" },
  { code: "sr", label: "SR", title: "Српски" },
];

const roleOptions = computed(() => [
  { value: "mobility_planner", label: ui.value.plannerShort, title: t.value.plannerRole },
  { value: "mobility_analyst", label: ui.value.analystShort, title: t.value.analystRole },
]);

const initials = computed(() =>
  (state.actor?.name ?? "··")
    .split(/[\s(]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join(""),
);

function setLanguage(code: string) {
  state.locale = code as PristinaLocale;
}

function switchRole(value: unknown) {
  void signInAs(value as Role);
}

async function useBearer() {
  if (await signInWithBearer(bearer.value)) bearer.value = "";
}

onMounted(initStore);
</script>

<template>
  <AppShell
    v-model:active="state.view"
    theme="theme-transit"
    :brand-title="ui.brand"
    :brand-subtitle="ui.brandSub"
    :crumb-root="ui.crumbRoot"
    :nav="nav"
    :languages="languages"
    :language="state.locale"
    :labels="{ menu: ui.menu, close: ui.closeNav, language: ui.language, navigation: ui.navLabel, skip: ui.skip }"
    @update:language="setLanguage"
  >
    <template #emblem><Emblem /></template>

    <template #status>
      <span class="g-status-pill" :title="state.snapshots.find((s) => s.snapshot_id === state.snapshotId)?.period_label">
        <span class="g-live" />{{ ui.snapshot }} <code>{{ state.snapshotId }}</code>
      </span>
      <span v-if="!isPlanner && state.actor" class="g-tag g-tag--lg"><GIcon name="lock" :size="12" />{{ ui.readOnly }}</span>
    </template>

    <template #actions>
      <button
        v-if="state.view === 'corridors'"
        type="button"
        class="g-btn g-btn--primary g-btn--sm"
        :disabled="!state.profile"
        :title="t.profiles.committeePacketPdf"
        @click="downloadRoutePacket('pdf')"
      >
        <GIcon name="download" :size="14" /><span class="g-hide-sm">{{ t.profiles.committeePacketPdf }}</span>
      </button>
      <button
        v-else-if="state.view === 'flags' && selectedFlag"
        type="button"
        class="g-btn g-btn--primary g-btn--sm"
        :title="t.flags.downloadPdf"
        @click="downloadFlagBrief(selectedFlag.flag_id, 'pdf')"
      >
        <GIcon name="download" :size="14" /><span class="g-hide-sm">{{ t.flags.downloadPdf }}</span>
      </button>
    </template>

    <template #notice>
      <GovernanceNotice :label="ui.preparatoryLabel" :text="t.preparatoryBanner" :more-label="ui.more" :less-label="ui.less">
        <span class="g-tag g-tag--ok g-hide-sm"><GIcon name="shield-check" :size="12" />{{ t.staffBadge }}</span>
      </GovernanceNotice>
    </template>

    <template #sidebar-footer>
      <div class="g-side-block">
        <div class="g-eyebrow">{{ ui.session }}</div>
        <div class="g-identity">
          <span class="g-avatar">{{ initials }}</span>
          <div class="g-truncate">
            <div class="g-identity-name g-truncate">{{ state.actor?.name ?? "—" }}</div>
            <div class="g-identity-role g-mono">{{ state.actor?.roles.join(", ") ?? t.signInPrompt }}</div>
          </div>
        </div>
        <div class="g-field">
          <span class="g-hint">{{ ui.devRole }}</span>
          <SegmentedControl
            :model-value="state.role"
            :options="roleOptions"
            :disabled="state.authBusy"
            size="sm"
            block
            :aria-label="t.roleLabel"
            @update:model-value="switchRole"
          />
        </div>
        <details class="oidc">
          <summary><GIcon name="key" :size="13" />{{ ui.oidcToggle }}</summary>
          <form class="oidc-form" @submit.prevent="useBearer">
            <input v-model="bearer" class="g-input g-input--sm g-input--mono" :placeholder="t.oidcPlaceholder" autocomplete="off" />
            <button type="submit" class="g-btn g-btn--sm g-btn--dark" :disabled="!bearer.trim() || state.authBusy">
              {{ t.oidcSignInAction }}
            </button>
          </form>
        </details>
        <p v-if="state.authError" class="auth-error" role="alert">{{ state.authError }}</p>
      </div>
      <p class="g-side-note">
        <span class="g-tag g-tag--ok"><GIcon name="shield-check" :size="12" />{{ t.staffBadge }}</span>
      </p>
    </template>

    <Transition name="g-view" mode="out-in">
      <KeepAlive>
        <component :is="VIEWS[state.view]" :key="state.view" />
      </KeepAlive>
    </Transition>

    <template #footer>
      <p class="foot-1244"><strong>{{ t.footnote }}</strong></p>
      <p>{{ t.syntheticNote }}</p>
      <p><GIcon name="shield-check" :size="12" style="display: inline; vertical-align: -2px" /> {{ ui.noBorders }} · GENIE.AI</p>
    </template>
  </AppShell>

  <SlideOver
    v-model:open="state.evidence.open"
    :eyebrow="t.flags.evidenceDrawerTitle"
    :title="state.evidence.name"
    :subtitle="state.evidence.loading ? '' : `${state.evidence.docId} · ${state.evidence.chunks.length} ${t.flags.chunksLabel}`"
    :close-label="t.close"
    width="560px"
  >
    <div v-if="state.evidence.loading" class="ev-loading">
      <span class="g-skel" />
      <span class="g-skel g-skel--short" />
      <span class="g-skel" style="height: 80px" />
    </div>
    <div v-else-if="state.evidence.error" class="g-callout g-callout--danger">
      <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
      <div class="g-callout-body">{{ state.evidence.error }}</div>
    </div>
    <ol v-else class="ev-list">
      <li v-for="ch in state.evidence.chunks" :key="ch.locator" class="ev-chunk">
        <div class="ev-head">
          <code>{{ ch.locator }}</code>
          <span class="g-tag g-tag--mono">{{ ch.original_language }}</span>
        </div>
        <div class="ev-pane">
          <div class="ev-label">{{ t.chatLabels.englishSsot }}</div>
          <p>{{ ch.snippet }}</p>
        </div>
        <div v-if="ch.original_excerpt" class="ev-pane ev-pane--orig">
          <div class="ev-label">{{ t.flags.originalLabel }} · {{ ch.original_language }}</div>
          <p>{{ ch.original_excerpt }}</p>
        </div>
      </li>
    </ol>
  </SlideOver>

  <ToastStack :items="toaster.items" :close-label="t.close" @dismiss="toaster.dismiss" />
</template>

<style scoped>
.oidc summary {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 560;
  color: var(--g-ink-3);
  cursor: pointer;
  list-style: none;
}

.oidc summary::-webkit-details-marker {
  display: none;
}

.oidc[open] summary {
  color: var(--g-ink);
}

.oidc-form {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
}

.auth-error {
  font-size: 11.5px;
  color: var(--g-danger);
  overflow-wrap: anywhere;
}

.foot-1244 strong {
  font-weight: 600;
}

.ev-loading {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ev-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.ev-chunk {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px;
  border-radius: 12px;
  background: var(--g-inset);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.ev-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ev-head code {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--g-accent-ink);
}

.ev-pane {
  padding-left: 12px;
  border-left: 2px solid var(--g-accent);
}

.ev-pane--orig {
  border-left-color: var(--g-accent-2);
}

.ev-label {
  margin-bottom: 3px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.ev-pane p {
  font-size: 13.5px;
  line-height: 1.6;
}
</style>
