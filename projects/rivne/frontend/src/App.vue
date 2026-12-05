<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { AppShell, GIcon, GovernanceNotice, ProgressRing, SlideOver, ToastStack } from "@genai-cities/genie-ui";
import { computed, onMounted } from "vue";
import CatalogueInspector from "./components/CatalogueInspector.vue";
import Emblem from "./components/Emblem.vue";
import type { RivneLocale } from "./locales.ts";
import { downloadReport, initStore, isRunStale, signOutAdvisor, state, t, toaster, ui } from "./store.ts";
import AdvisorView from "./views/AdvisorView.vue";
import ChatView from "./views/ChatView.vue";
import ProfileView from "./views/ProfileView.vue";
import ScenariosView from "./views/ScenariosView.vue";

const VIEWS = { profile: ProfileView, scenarios: ScenariosView, chat: ChatView, advisor: AdvisorView };

const stale = computed(() => isRunStale.value || state.staleConflict !== null);

const nav = computed(() => [
  { id: "profile", label: ui.value.nav.profile, short: ui.value.navShort.profile, icon: "building" },
  {
    id: "scenarios",
    label: ui.value.nav.scenarios,
    short: ui.value.navShort.scenarios,
    icon: "chart",
    badge: stale.value ? "409" : state.run ? state.run.scenarios.length : null,
    badgeTone: stale.value ? ("danger" as const) : ("accent" as const),
  },
  { id: "chat", label: ui.value.nav.chat, short: ui.value.navShort.chat, icon: "chat" },
  {
    id: "advisor",
    label: ui.value.nav.advisor,
    short: ui.value.navShort.advisor,
    icon: "shield-check",
    badge: state.advisor ? state.queue.length || null : null,
    badgeTone: "neutral" as const,
  },
]);

const languages = [
  { code: "en", label: "EN", title: "English" },
  { code: "uk", label: "UK", title: "Українська" },
];

const initials = computed(() =>
  (state.advisor?.name ?? ui.value.anonymousName)
    .split(/[\s(]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join(""),
);

function setLanguage(code: string) {
  state.locale = code as RivneLocale;
}

onMounted(initStore);
</script>

<template>
  <AppShell
    v-model:active="state.view"
    theme="theme-energy"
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
      <span class="g-status-pill" :title="state.advisor?.name">
        <span class="g-live" :class="{ 'is-advisor': state.advisor }" />
        <template v-if="state.advisor">{{ ui.advisorPill }} · {{ state.advisor.name.split(" (")[0] }}</template>
        <template v-else>{{ ui.anonymousPill }}</template>
      </span>
      <span class="g-tag g-tag--lg g-tag--mono dbn-tag">DBN V.2.6-31:2021</span>
    </template>

    <template #actions>
      <button
        v-if="state.view === 'scenarios' && state.run"
        type="button"
        class="g-btn g-btn--primary g-btn--sm"
        :disabled="state.exporting !== null"
        :title="t.scenarios.downloadPdf"
        @click="downloadReport('pdf')"
      >
        <span v-if="state.exporting === 'pdf'" class="g-spin" /><GIcon v-else name="download" :size="14" />
        <span class="g-hide-sm">{{ t.scenarios.downloadPdf }}</span>
      </button>
      <button v-else type="button" class="g-btn g-btn--ghost g-btn--sm" :title="ui.catalogueOpen" @click="state.catalogueOpen = true">
        <GIcon name="layers" :size="14" /><span class="g-hide-sm">{{ ui.catalogueShort }}</span>
      </button>
    </template>

    <template #notice>
      <GovernanceNotice :label="ui.noticeLabel" :text="t.disclaimerBanner" :more-label="ui.more" :less-label="ui.less">
        <span class="g-tag g-tag--warn g-hide-sm"><GIcon name="lock" :size="12" />OPSEC · ІТП ≠ ЦТП</span>
      </GovernanceNotice>
    </template>

    <template #sidebar>
      <div class="g-side-block bld">
        <div class="g-eyebrow">{{ ui.activeBuilding }}</div>
        <button v-if="state.profile" type="button" class="bld-card" @click="state.view = 'profile'">
          <ProgressRing :value="state.profile.completeness_score" :size="38" :stroke="4" tone="ok">
            <span class="bld-pct">{{ state.profile.completeness_score }}</span>
          </ProgressRing>
          <span class="bld-text">
            <span class="bld-name">{{ ui.trackOptions[state.profile.track]?.label }}</span>
            <span class="bld-id g-mono">{{ state.profile.profile_id }} · v{{ state.profile.version }}</span>
            <span v-if="stale" class="bld-stale"><GIcon name="alert" :size="11" />409 STALE</span>
            <span v-else-if="state.run" class="bld-run g-mono">{{ state.run.run_id }}</span>
          </span>
        </button>
        <p v-else class="bld-empty">
          <strong>{{ ui.noBuilding }}</strong>
          {{ ui.noBuildingHint }}
        </p>
      </div>
    </template>

    <template #sidebar-footer>
      <div class="g-side-block">
        <div class="g-eyebrow">{{ ui.session }}</div>
        <div class="g-identity">
          <span class="g-avatar" :class="{ 'is-anon': !state.advisor }">{{ initials }}</span>
          <div class="g-truncate">
            <div class="g-identity-name g-truncate">{{ state.advisor?.name ?? ui.anonymousName }}</div>
            <div class="g-identity-role g-mono g-truncate">{{ state.advisor?.roles.join(", ") ?? ui.anonymousRole }}</div>
          </div>
        </div>
        <button v-if="state.advisor" type="button" class="g-btn g-btn--sm g-btn--ghost g-btn--block" @click="signOutAdvisor">
          <GIcon name="logout" :size="13" />{{ ui.signOutShort }}
        </button>
        <button v-else type="button" class="g-btn g-btn--sm g-btn--ghost g-btn--block" @click="state.view = 'advisor'">
          <GIcon name="shield-check" :size="13" />{{ ui.nav.advisor }}
        </button>
      </div>
    </template>

    <Transition name="g-view" mode="out-in">
      <KeepAlive>
        <component :is="VIEWS[state.view]" :key="state.view" />
      </KeepAlive>
    </Transition>

    <template #footer>
      <p>{{ t.opsecCtpNotice }}</p>
      <p>{{ t.footerText }}</p>
    </template>
  </AppShell>

  <SlideOver
    v-model:open="state.catalogueOpen"
    :eyebrow="ui.catalogueOpen"
    :title="ui.catalogueTitle"
    :subtitle="state.catalogue ? `${state.catalogue.catalogue_version} · ${state.catalogue.validation_status}` : ''"
    :close-label="ui.close"
    width="560px"
  >
    <CatalogueInspector />
  </SlideOver>

  <ToastStack :items="toaster.items" :close-label="ui.close" @dismiss="toaster.dismiss" />
</template>

<style scoped>
.g-live.is-advisor {
  background: #6d28d9;
}

@media (max-width: 1320px) {
  .dbn-tag {
    display: none;
  }
}

.g-avatar.is-anon {
  background: var(--g-inset-2);
  color: var(--g-ink-2);
}

.bld-card {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  margin-top: 8px;
  padding: 9px 10px;
  border: 0;
  border-radius: 10px;
  background: var(--g-sheet);
  box-shadow: inset 0 0 0 1px var(--g-line);
  text-align: left;
  cursor: pointer;
}

.bld-card:hover {
  box-shadow: inset 0 0 0 1px var(--g-line-3);
}

.bld-pct {
  font-size: 10.5px;
  font-weight: 700;
  color: var(--g-ink);
}

.bld-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.bld-name {
  font-size: 12.5px;
  font-weight: 620;
  color: var(--g-ink);
}

.bld-id,
.bld-run {
  font-size: 10.5px;
  color: var(--g-ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bld-stale {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--g-danger);
}

.bld-empty {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--g-ink-3);
}

.bld-empty strong {
  display: block;
  color: var(--g-ink-2);
}
</style>
