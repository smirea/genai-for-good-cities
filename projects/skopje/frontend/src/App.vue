<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { AppShell, GIcon, GovernanceNotice, SegmentedControl, type SegValue, SlideOver, ToastStack } from "@genai-cities/genie-ui";
import { computed, onMounted, ref } from "vue";
import AuditTimeline from "./components/AuditTimeline.vue";
import Emblem from "./components/Emblem.vue";
import ExportMenu from "./components/ExportMenu.vue";
import type { SkopjeLang } from "./locales.ts";
import {
  activeTreeCount,
  actorName,
  hasPendingOutbox,
  initStore,
  obligationStats,
  pendingCount,
  reconcileOutbox,
  signInAs,
  signInWithBearer,
  state,
  t,
  toaster,
  ui,
  zoneFeatures,
} from "./store.ts";
import type { StaffRole } from "./types.ts";
import ImpactView from "./views/ImpactView.vue";
import ObligationsView from "./views/ObligationsView.vue";
import ReviewView from "./views/ReviewView.vue";
import SpatialView from "./views/SpatialView.vue";

const VIEWS = { review: ReviewView, spatial: SpatialView, obligations: ObligationsView, impact: ImpactView };

const nav = computed(() => [
  {
    id: "review",
    label: ui.value.nav.review,
    short: ui.value.navShort.review,
    icon: "inbox",
    badge: pendingCount.value || null,
    badgeTone: "accent" as const,
  },
  { id: "spatial", label: ui.value.nav.spatial, short: ui.value.navShort.spatial, icon: "map" },
  {
    id: "obligations",
    label: ui.value.nav.obligations,
    short: ui.value.navShort.obligations,
    icon: "calendar",
    badge: obligationStats.value.overdue || null,
    badgeTone: "danger" as const,
  },
  { id: "impact", label: ui.value.nav.impact, short: ui.value.navShort.impact, icon: "thermo" },
]);

const languages = [
  { code: "en", label: "EN", title: "English" },
  { code: "mk", label: "MK", title: "Македонски" },
  { code: "sq", label: "SQ", title: "Shqip" },
];

const roleOptions = computed(() =>
  (["cadastre_approver", "cadastre_reviewer", "gis_planner"] as const).map((r) => ({
    value: r,
    label: ui.value.roleShort[r] ?? r,
    title: t.value.roles[r],
  })),
);

const initials = computed(() =>
  (state.actor ? actorName.value : "?")
    .split(/[\s(]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join(""),
);

const bearer = ref("");

function setLanguage(code: string) {
  state.locale = code as SkopjeLang;
}

function setRole(value: SegValue) {
  if (value !== state.role) void signInAs(value as StaffRole);
}

async function submitBearer() {
  if (await signInWithBearer(bearer.value.trim())) bearer.value = "";
}

onMounted(initStore);
</script>

<template>
  <AppShell
    v-model:active="state.view"
    theme="theme-forestry"
    :brand-title="ui.brand"
    :brand-subtitle="ui.brandSub"
    :crumb-root="ui.crumbRoot"
    :nav="nav"
    :languages="languages"
    :language="state.locale"
    :labels="{
      menu: ui.menu,
      close: ui.closeNav,
      language: ui.language,
      navigation: ui.navLabel,
      skip: ui.skip,
      themeToDark: ui.themeToDark,
      themeToLight: ui.themeToLight,
    }"
    @update:language="setLanguage"
  >
    <template #emblem><Emblem /></template>

    <template #status>
      <span class="g-status-pill" :title="state.actor ? t.roles[state.role] : ui.signedOut">
        <span class="g-live" :class="`is-${state.role}`" />
        {{ state.actor ? ui.roleShort[state.role] : ui.signedOut }}
      </span>
      <span class="g-tag g-tag--lg g-tag--mono">v{{ state.cadastreVersion }}</span>
      <span class="g-tag g-tag--lg g-tag--dark portal-tag" :title="ui.portalTag">
        <GIcon name="lock" :size="12" /><span class="portal-long">{{ ui.portalTag }}</span><span class="portal-short">{{ ui.portalTagShort }}</span>
      </span>
    </template>

    <template #actions>
      <ExportMenu />
      <button type="button" class="g-btn g-btn--ghost g-btn--sm" :title="t.audit.drawerTitle"
        :aria-label="`${ui.auditBtn} · ${state.audit.length}`"
        @click="state.auditOpen = true"
      >
        <GIcon name="history" :size="14" /><span class="g-hide-sm">{{ ui.auditBtn }}</span>
        <span class="audit-n">{{ state.audit.length }}</span>
      </button>
    </template>

    <template #notice>
      <GovernanceNotice :label="ui.noticeLabel" :text="t.governanceBanner" :more-label="ui.more" :less-label="ui.less">
        <span class="g-tag g-tag--accent g-tag--mono g-hide-sm"><GIcon name="lock" :size="12" />staff_only</span>
      </GovernanceNotice>
    </template>

    <template #sidebar>
      <div class="g-side-block">
        <div class="side-head">
          <span class="g-eyebrow">{{ ui.cadastreStats }}</span>
          <span class="g-tag g-tag--mono">v{{ state.cadastreVersion }}</span>
        </div>
        <div class="side-stats">
          <button type="button" class="side-stat" @click="state.view = 'spatial'">
            <span class="side-v is-tree">{{ activeTreeCount }}</span>
            <span class="side-l">{{ ui.trees }}</span>
          </button>
          <button type="button" class="side-stat" @click="state.view = 'spatial'">
            <span class="side-v">{{ zoneFeatures.length }}</span>
            <span class="side-l">{{ ui.zones }}</span>
          </button>
          <button type="button" class="side-stat" @click="state.view = 'review'">
            <span class="side-v is-pending">{{ pendingCount }}</span>
            <span class="side-l">{{ ui.pending }}</span>
          </button>
        </div>
        <button
          v-if="obligationStats.overdue"
          type="button"
          class="side-alert"
          @click="
            state.view = 'obligations';
            state.oblFilter = 'overdue';
          "
        >
          <GIcon name="clock" :size="13" />
          <span>{{ obligationStats.overdue }} {{ t.obligations.overdue.toLowerCase() }} · {{ obligationStats.excludedTrees }} {{ ui.excludedTrees.toLowerCase() }}</span>
        </button>
      </div>
    </template>

    <template #sidebar-footer>
      <div class="g-side-block">
        <div class="g-eyebrow">{{ ui.session }}</div>
        <div class="g-identity">
          <span class="g-avatar">{{ initials }}</span>
          <div class="g-truncate">
            <div class="g-identity-name g-truncate">{{ actorName }}</div>
            <div class="g-identity-role g-mono g-truncate">{{ state.actor?.roles.join(", ") ?? "—" }}</div>
          </div>
        </div>
        <div class="dev-role">
          <span class="g-label">{{ ui.devRole }}</span>
          <SegmentedControl
            :model-value="state.role"
            :options="roleOptions"
            :aria-label="ui.devRole"
            :disabled="state.authBusy"
            size="sm"
            block
            @update:model-value="setRole"
          />
        </div>
        <details class="oidc">
          <summary><GIcon name="key" :size="12" />{{ ui.oidcToggle }}</summary>
          <form class="oidc-form" @submit.prevent="submitBearer">
            <input v-model="bearer" class="g-input g-input--sm g-input--mono" :placeholder="t.oidcPlaceholder" autocomplete="off" spellcheck="false" />
            <button type="submit" class="g-btn g-btn--sm g-btn--block" :disabled="!bearer.trim() || state.authBusy">
              {{ t.oidcSignInAction }}
            </button>
          </form>
        </details>
        <p v-if="state.authError" class="auth-err">{{ state.authError }}</p>
      </div>
    </template>

    <Transition name="g-view-alert">
      <div v-if="hasPendingOutbox" class="g-callout g-callout--danger outbox">
        <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
        <div class="g-callout-body">
          <div class="g-callout-title">{{ ui.outboxTitle }}</div>
          {{ ui.outboxBody }}
        </div>
        <button type="button" class="g-btn g-btn--sm g-btn--danger" :disabled="state.outboxBusy" @click="reconcileOutbox">
          <span v-if="state.outboxBusy" class="g-spin" /><GIcon v-else name="refresh" :size="13" />{{ ui.reconcile }}
        </button>
      </div>
    </Transition>

    <Transition name="g-view" mode="out-in">
      <KeepAlive>
        <component :is="VIEWS[state.view]" :key="state.view" />
      </KeepAlive>
    </Transition>

    <template #footer>
      <p>{{ t.footerNote }}</p>
    </template>
  </AppShell>

  <SlideOver
    v-model:open="state.auditOpen"
    :eyebrow="ui.auditBtn"
    :title="t.audit.drawerTitle"
    :subtitle="ui.auditSub"
    :close-label="ui.close"
    width="500px"
  >
    <AuditTimeline />
  </SlideOver>

  <ToastStack :items="toaster.items" :close-label="ui.close" @dismiss="toaster.dismiss" />
</template>

<style scoped>
.g-live.is-cadastre_reviewer {
  background: var(--g-info);
}

.g-live.is-gis_planner {
  background: var(--g-ink-3);
}

.portal-short {
  display: none;
}

@media (max-width: 1440px) {
  .portal-long {
    display: none;
  }

  .portal-short {
    display: inline;
  }
}

@media (max-width: 1023px) {
  .portal-tag {
    display: none;
  }
}

.audit-n {
  min-width: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--g-inset-2);
  font-size: 10.5px;
  font-weight: 700;
  line-height: 17px;
  text-align: center;
  color: var(--g-ink-2);
  font-variant-numeric: tabular-nums;
}

.side-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.side-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.side-stat {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 1px;
  padding: 7px 8px;
  border: 0;
  border-radius: 9px;
  background: var(--g-sheet);
  box-shadow: inset 0 0 0 1px var(--g-line);
  text-align: left;
  cursor: pointer;
}

.side-stat:hover {
  box-shadow: inset 0 0 0 1px var(--g-line-3);
}

.side-v {
  font-family: var(--g-font-display);
  font-size: 19px;
  font-weight: 680;
  letter-spacing: -0.02em;
  line-height: 1.1;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
}

.side-v.is-tree {
  color: var(--g-accent);
}

.side-v.is-pending {
  color: var(--g-warn);
}

.side-l {
  font-size: 10.5px;
  line-height: 1.2;
  color: var(--g-ink-3);
}

.side-alert {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  border: 0;
  border-radius: 8px;
  background: var(--g-danger-soft);
  color: var(--g-danger);
  font-size: 11.5px;
  font-weight: 620;
  text-align: left;
  cursor: pointer;
}

.dev-role {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.oidc summary {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--g-ink-3);
  cursor: pointer;
  list-style: none;
}

.oidc summary::-webkit-details-marker {
  display: none;
}

.oidc[open] summary {
  color: var(--g-ink-2);
}

.oidc-form {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 7px;
}

.auth-err {
  font-size: 11.5px;
  line-height: 1.4;
  color: var(--g-danger);
  overflow-wrap: anywhere;
}

.outbox {
  align-items: center;
  margin-bottom: 16px;
}

.outbox .g-btn {
  flex: none;
}

.g-view-alert-enter-active,
.g-view-alert-leave-active {
  transition: opacity 0.2s;
}

.g-view-alert-enter-from,
.g-view-alert-leave-to {
  opacity: 0;
}

@media (max-width: 640px) {
  .outbox {
    flex-wrap: wrap;
  }
}
</style>
