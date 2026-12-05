<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon, ProgressRing } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { fieldLabel, state, t, TIER_ORDER, tierTone, ui } from "../store.ts";

const profile = computed(() => state.profile);

const ringTone = computed(() => {
  const score = profile.value?.completeness_score ?? 0;
  return score >= 80 ? "ok" : score >= 50 ? "warn" : "danger";
});

const tiers = computed(() => {
  const summary = profile.value?.provenance_summary ?? {};
  const total = Math.max(
    1,
    TIER_ORDER.reduce((sum, tier) => sum + (summary[tier]?.length ?? 0), 0),
  );
  return TIER_ORDER.map((tier) => {
    const count = summary[tier]?.length ?? 0;
    return { tier, count, pct: (count / total) * 100, tone: tierTone(tier) };
  });
});
</script>

<template>
  <section class="g-sheet ps">
    <header class="g-sheet-head">
      <div>
        <h2 class="g-sheet-title">{{ ui.statusTitle }}</h2>
        <p v-if="profile" class="g-sheet-sub g-mono">{{ profile.profile_id }}</p>
      </div>
      <span v-if="profile" class="g-tag g-tag--accent g-tag--mono">v{{ profile.version }}</span>
    </header>

    <div class="g-sheet-section ps-top">
      <ProgressRing
        :value="profile?.completeness_score ?? 0"
        :size="104"
        :stroke="9"
        :tone="ringTone"
        :label="`${t.profile.completenessLabel}: ${profile?.completeness_score ?? 0}%`"
      >
        <template v-if="profile">
          <span class="ps-score">{{ profile.completeness_score }}<small>%</small></span>
          <span class="ps-score-sub">{{ ui.ringShort }}</span>
        </template>
        <span v-else class="ps-score ps-score--empty">—</span>
      </ProgressRing>
      <div class="ps-top-text">
        <template v-if="profile">
          <div class="ps-kicker">{{ ui.serverScore }}</div>
          <p v-if="profile.missing_fields.length === 0" class="ps-ok"><GIcon name="check" :size="14" />{{ ui.missingNone }}</p>
          <template v-else>
            <p class="ps-miss-label">{{ t.profile.missingFieldsLabel }}</p>
            <div class="ps-miss">
              <span v-for="f in profile.missing_fields" :key="f" class="g-tag g-tag--warn g-tag--wrap">{{ fieldLabel(f) }}</span>
            </div>
          </template>
        </template>
        <template v-else>
          <div class="ps-kicker">{{ ui.ringPending }}</div>
          <p class="ps-hint">{{ ui.ringPendingHint }}</p>
        </template>
      </div>
    </div>

    <div class="g-sheet-section">
      <div class="g-eyebrow">{{ ui.tiersTitle }}</div>
      <ul class="tiers">
        <li v-for="row in tiers" :key="row.tier" class="tier" :data-tone="row.tone" :data-empty="row.count === 0">
          <div class="tier-head">
            <span class="tier-dot" />
            <span class="tier-name">{{ t.provenanceLabels[row.tier] }}</span>
            <span class="tier-count g-num">{{ row.count }}</span>
          </div>
          <div class="tier-track"><span class="tier-fill" :style="{ width: `${row.pct}%` }" /></div>
          <div class="tier-hint">{{ ui.tierHints[row.tier] }}</div>
        </li>
      </ul>
    </div>

    <div class="g-sheet-section ps-notes">
      <div class="g-callout g-callout--warn">
        <span class="g-callout-icon"><GIcon name="shield-alert" :size="16" /></span>
        <div class="g-callout-body">
          <div class="g-callout-title">{{ ui.scopeTitle }} · ІТП / ЦТП</div>
          {{ t.opsecCtpNotice }}
        </div>
      </div>
      <div class="g-callout g-callout--plain">
        <span class="g-callout-icon"><GIcon name="lock" :size="16" /></span>
        <div class="g-callout-body">
          <div class="g-callout-title">{{ ui.privacyTitle }}</div>
          {{ t.privacyNote }}
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.ps-top {
  display: flex;
  align-items: center;
  gap: 18px;
}

.ps-score {
  font-family: var(--g-font-display);
  font-size: 26px;
  font-weight: 680;
  letter-spacing: -0.03em;
  line-height: 1;
  color: var(--g-ink);
}

.ps-score small {
  font-size: 14px;
  font-weight: 600;
  color: var(--g-ink-3);
}

.ps-score--empty {
  color: var(--g-ink-3);
}

.ps-score-sub {
  margin-top: 3px;
  max-width: 70px;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.04em;
  line-height: 1.15;
  text-align: center;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.ps-top-text {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.ps-kicker {
  font-size: 13.5px;
  font-weight: 640;
  color: var(--g-ink);
}

.ps-hint,
.ps-miss-label {
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--g-ink-3);
}

.ps-ok {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 560;
  color: var(--g-ok);
}

.ps-miss {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.tiers {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 10px 0 0;
  padding: 0;
  list-style: none;
}

.tier {
  --tier: var(--g-accent);
}

.tier[data-tone="ok"] {
  --tier: var(--g-ok);
}

.tier[data-tone="info"] {
  --tier: var(--g-accent-2);
}

.tier[data-tone="warn"] {
  --tier: var(--g-warn-bar);
}

.tier-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.tier-dot {
  width: 8px;
  height: 8px;
  border-radius: 3px;
  background: var(--tier);
}

.tier-name {
  flex: 1;
  min-width: 0;
  font-weight: 560;
  color: var(--g-ink);
}

.tier-count {
  font-weight: 650;
  color: var(--g-ink);
}

.tier[data-empty="true"] .tier-name,
.tier[data-empty="true"] .tier-count {
  color: var(--g-ink-3);
}

.tier-track {
  height: 5px;
  margin: 6px 0 4px;
  border-radius: 99px;
  background: var(--g-inset-2);
  overflow: hidden;
}

.tier-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--tier);
  transition: width 0.5s var(--g-ease);
}

.tier-hint {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.ps-notes {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
</style>
