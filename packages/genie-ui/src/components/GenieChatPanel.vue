<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed, nextTick, onActivated, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import type { ChatLabels, ChatMetadata, GenieBffClient, SourceDocumentChip } from "../apiClient.ts";
import { parseRichText, type RichBlock } from "../markdown.ts";
import type { SegValue } from "../ui-types.ts";
import { errorText } from "../utils.ts";
import GIcon from "./Icon.vue";
import SegmentedControl from "./SegmentedControl.vue";

const DEFAULT_LABELS: Required<ChatLabels> = {
  queryRole: "Query",
  assistantRole: "GENIE.AI Assistant",
  grounded: "Grounded",
  abstained: "Abstained / Clarification",
  retrieval: "Retrieval",
  mode: "Mode",
  translation: "Translation",
  trace: "Trace",
  ask: "Ask",
  retrieving: "Retrieving grounded evidence…",
  sourceViewerLabel: "Source Evidence Viewer",
  originalLanguage: "Original language",
  englishSsot: "English SSOT",
  original: "Original",
  close: "Close",
  bandHigh: "high",
  bandModerate: "moderate",
  bandLow: "low",
  bandNone: "none",
  sources: "Sources",
  evidence: "Evidence",
  evidenceEmpty: "Cited sources appear here. Select one to compare the English SSOT passage with the original-language record.",
  newChat: "New conversation",
  composerHint: "Enter to send · Shift + Enter for a new line",
  readerBoth: "Both",
  loadingSource: "Loading source…",
  citedPassage: "Cited passage",
  emptyTitle: "Ask the grounded evidence base",
  streaming: "Composing grounded answer",
  translationNative: "Answered from original-language sources",
  translationOffline: "Shown in English · translation model offline",
  translationFailed: "Shown in English · translation unavailable",
  translationRefused: "Language not enabled",
};

interface DisplayMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
  sources?: SourceDocumentChip[];
  metadata?: ChatMetadata | null;
}

interface SourcePayload {
  document_id: string;
  document_name: string;
  original_language: string;
  chunks: Array<{ locator: string; text: string; original_text: string }>;
}

const props = defineProps<{
  client: GenieBffClient;
  language: string;
  placeholder?: string;
  categoryLabels?: string[];
  stickyGraphs?: string[];
  profileId?: string;
  extraHeaders?: Record<string, string>;
  suggestedPrompts?: string[];
  footerNote?: string;
  labels?: Partial<ChatLabels>;
  title?: string;
  subtitle?: string;
}>();

const ui = computed<Required<ChatLabels>>(() => {
  const merged = { ...DEFAULT_LABELS };
  for (const [k, v] of Object.entries(props.labels ?? {})) {
    if (v !== undefined) (merged as Record<string, string>)[k] = v;
  }
  return merged;
});

const input = ref("");
const busy = ref(false);
const errorMsg = ref("");
const messages = ref<DisplayMessage[]>([]);
const scroller = ref<HTMLElement | null>(null);
const composer = ref<HTMLTextAreaElement | null>(null);
const root = ref<HTMLElement | null>(null);
const fitPx = ref<number | null>(null);
let seq = 0;

// Size the panel so its composer lands above the fold and above any fixed bottom navigation.
function fitToViewport() {
  const el = root.value;
  if (!el || !el.offsetParent) return;
  const top = el.getBoundingClientRect().top + window.scrollY;
  const nav = document.querySelector<HTMLElement>(".g-bottom-nav");
  const navHeight = nav && getComputedStyle(nav).display !== "none" ? nav.offsetHeight : 0;
  fitPx.value = Math.round(Math.min(820, window.innerHeight - top - navHeight - 14));
}

function scheduleFit() {
  requestAnimationFrame(() => fitToViewport());
}

onMounted(() => {
  window.addEventListener("resize", scheduleFit);
  void nextTick(scheduleFit);
});
onActivated(() => void nextTick(scheduleFit));
onBeforeUnmount(() => window.removeEventListener("resize", scheduleFit));

const rail = reactive<{
  open: boolean;
  loading: boolean;
  active: SourceDocumentChip | null;
  payload: SourcePayload | null;
  error: string;
}>({ open: false, loading: false, active: null, payload: null, error: "" });
const readerMode = ref<SegValue>("both");

const richCache = new WeakMap<object, { src: string; blocks: RichBlock[] }>();
function rich(msg: DisplayMessage): RichBlock[] {
  const hit = richCache.get(msg);
  if (hit && hit.src === msg.content) return hit.blocks;
  const blocks = parseRichText(msg.content);
  richCache.set(msg, { src: msg.content, blocks });
  return blocks;
}

const allSources = computed(() => {
  const seen = new Map<string, SourceDocumentChip>();
  for (const m of messages.value) {
    for (const s of m.sources ?? []) {
      const key = `${s.document_id}::${s.locator ?? ""}`;
      const prev = seen.get(key);
      if (!prev || s.score > prev.score) seen.set(key, s);
    }
  }
  return [...seen.values()].sort((a, b) => b.score - a.score);
});

function bandOf(meta: ChatMetadata): "high" | "moderate" | "low" | "none" {
  const band =
    meta.retrieval_quality_band ??
    (meta.confidence_score >= 0.72 ? "high" : meta.confidence_score >= 0.45 ? "moderate" : "low");
  return band === "high" || band === "moderate" || band === "none" ? band : "low";
}

function bandLabel(meta: ChatMetadata): string {
  const band = bandOf(meta);
  if (band === "high") return ui.value.bandHigh;
  if (band === "moderate") return ui.value.bandModerate;
  if (band === "none") return ui.value.bandNone;
  return ui.value.bandLow;
}

function translationTag(meta: ChatMetadata): { tone: string; icon: string; text: string } | null {
  switch (meta.translation_status) {
    case "native_source":
      return { tone: "g-tag--ok", icon: "globe", text: ui.value.translationNative };
    case "offline_passthrough":
      return { tone: "g-tag--warn", icon: "globe", text: ui.value.translationOffline };
    case "failed":
      return { tone: "g-tag--warn", icon: "alert", text: ui.value.translationFailed };
    case "refused":
      return { tone: "g-tag--danger", icon: "lock", text: ui.value.translationRefused };
    default:
      return null;
  }
}

function bandBars(meta: ChatMetadata): number {
  return { high: 3, moderate: 2, low: 1, none: 0 }[bandOf(meta)];
}

function nearBottom(): boolean {
  const el = scroller.value;
  return !el || el.scrollHeight - el.scrollTop - el.clientHeight < 120;
}

async function scrollToEnd(force = false) {
  if (!force && !nearBottom()) return;
  await nextTick();
  const el = scroller.value;
  if (el) el.scrollTop = el.scrollHeight;
}

function autosize() {
  const el = composer.value;
  if (!el) return;
  el.style.height = "auto";
  el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
}

async function sendPrompt(text?: string) {
  const query = (text ?? input.value).trim();
  if (!query || busy.value) return;
  input.value = "";
  errorMsg.value = "";
  busy.value = true;
  await nextTick();
  autosize();

  const history = messages.value.map((m) => ({ role: m.role, content: m.content }));
  messages.value.push({ id: ++seq, role: "user", content: query });
  messages.value.push({ id: ++seq, role: "assistant", content: "", streaming: true });
  const assistantMsg = messages.value[messages.value.length - 1]!;
  void scrollToEnd(true);

  try {
    const result = await props.client.streamChat(
      {
        messages: [...history, { role: "user", content: query }],
        language: props.language,
        categoryLabels: props.categoryLabels,
        stickyGraphs: props.stickyGraphs,
        profileId: props.profileId,
        extraHeaders: props.extraHeaders,
      },
      (delta) => {
        assistantMsg.content += delta;
        void scrollToEnd();
      },
    );
    assistantMsg.streaming = false;
    assistantMsg.sources = result.source_documents;
    assistantMsg.metadata = result.metadata;
    void scrollToEnd();
  } catch (err) {
    errorMsg.value = errorText(err);
    messages.value.pop();
  } finally {
    busy.value = false;
  }
}

function onComposerKey(event: KeyboardEvent) {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    void sendPrompt();
  }
}

async function inspectSource(chip: SourceDocumentChip) {
  rail.open = true;
  rail.active = chip;
  rail.loading = true;
  rail.error = "";
  rail.payload = null;
  try {
    const q = chip.locator ? `?locator=${encodeURIComponent(chip.locator)}` : "";
    rail.payload = await props.client.getJson<SourcePayload>(
      `/api/documents/${encodeURIComponent(chip.document_id)}/source${q}`,
      props.extraHeaders ?? {},
    );
    await nextTick();
    document.querySelector(".g-reader-chunk.is-cited")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  } catch (err) {
    rail.error = errorText(err);
  } finally {
    rail.loading = false;
  }
}

function openCite(msg: DisplayMessage, n: number) {
  const chip = msg.sources?.[n - 1];
  if (chip) void inspectSource(chip);
}

function toggleEvidence() {
  rail.open = !(rail.open && rail.active === null);
  rail.active = null;
  rail.payload = null;
}

function backToList() {
  rail.active = null;
  rail.payload = null;
}

function resetConversation() {
  messages.value = [];
  errorMsg.value = "";
  rail.open = false;
  rail.active = null;
  rail.payload = null;
}

const readerOptions = computed(() => [
  { value: "both", label: ui.value.readerBoth },
  { value: "ssot", label: ui.value.englishSsot },
  { value: "original", label: ui.value.original },
]);

watch(
  () => props.language,
  () => {
    rail.payload = null;
    rail.active = null;
    void nextTick(scheduleFit);
  },
);

defineExpose({ sendPrompt });
</script>

<template>
  <section ref="root" class="g-chat" :aria-label="ui.assistantRole" :style="fitPx ? { '--chat-fit': `${fitPx}px` } : undefined">
    <div class="g-chat-grid" :class="{ 'has-rail': rail.open }">
      <div class="g-chat-main">
        <header class="g-chat-head">
          <span class="g-chat-avatar" aria-hidden="true"><GIcon name="spark" :size="16" :stroke="1.7" /></span>
          <div class="g-chat-head-text">
            <div class="g-chat-title">{{ title ?? ui.assistantRole }}</div>
            <div v-if="subtitle" class="g-chat-sub">{{ subtitle }}</div>
          </div>
          <div class="g-chat-head-actions">
            <slot name="context" />
            <button
              type="button"
              class="g-btn g-btn--sm"
              :class="{ 'is-on': rail.open }"
              :aria-pressed="rail.open"
              @click="toggleEvidence"
            >
              <GIcon name="file" :size="15" />
              <span class="g-hide-xs">{{ ui.evidence }}</span>
              <span class="g-count">{{ allSources.length }}</span>
            </button>
            <button
              v-if="messages.length"
              type="button"
              class="g-btn g-btn--sm g-btn--ghost g-btn--icon"
              :title="ui.newChat"
              :aria-label="ui.newChat"
              :disabled="busy"
              @click="resetConversation"
            >
              <GIcon name="plus" :size="16" />
            </button>
          </div>
        </header>

        <div ref="scroller" class="g-chat-scroll">
          <div v-if="messages.length === 0" class="g-chat-empty">
            <div class="g-chat-empty-mark" aria-hidden="true"><GIcon name="spark" :size="22" /></div>
            <h3 class="g-chat-empty-title">{{ ui.emptyTitle }}</h3>
            <p class="g-chat-empty-sub">{{ placeholder ?? ui.assistantRole }}</p>
            <div v-if="suggestedPrompts?.length" class="g-prompts">
              <button
                v-for="(prompt, idx) in suggestedPrompts"
                :key="prompt"
                type="button"
                class="g-prompt"
                :style="{ animationDelay: `${idx * 45}ms` }"
                @click="sendPrompt(prompt)"
              >
                <span class="g-prompt-idx">{{ String(idx + 1).padStart(2, "0") }}</span>
                <span class="g-prompt-text">{{ prompt }}</span>
                <GIcon name="arrow-up-right" :size="15" class="g-prompt-arrow" />
              </button>
            </div>
          </div>

          <ol v-else class="g-feed" role="log" aria-live="polite">
            <li v-for="msg in messages" :key="msg.id" class="g-msg" :class="`g-msg--${msg.role}`">
              <template v-if="msg.role === 'user'">
                <span class="g-sr-only">{{ ui.queryRole }}:</span>
                <div class="g-bubble">{{ msg.content }}</div>
              </template>

              <template v-else>
                <span class="g-msg-avatar" aria-hidden="true"><GIcon name="spark" :size="14" :stroke="1.7" /></span>
                <div class="g-msg-body">
                  <div class="g-msg-role">{{ ui.assistantRole }}</div>

                  <div v-if="msg.streaming && !msg.content" class="g-thinking" role="status">
                    <span class="g-thinking-dots" aria-hidden="true"><i /><i /><i /></span>
                    <span>{{ ui.retrieving }}</span>
                  </div>

                  <div v-else class="g-rich" :class="{ 'is-streaming': msg.streaming }">
                    <template v-for="(block, bi) in rich(msg)" :key="bi">
                      <p v-if="block.kind === 'p'">
                        <template v-for="(node, ni) in block.inlines" :key="ni">
                          <strong v-if="node.kind === 'strong'"><template v-for="(child, ci) in node.children" :key="ci"><button v-if="child.kind === 'cite'" type="button" class="g-cite" @click="openCite(msg, child.n)">{{ child.n }}</button><template v-else-if="child.kind === 'text'">{{ child.text }}</template></template></strong>
                          <button v-else-if="node.kind === 'cite'" type="button" class="g-cite" @click="openCite(msg, node.n)">{{ node.n }}</button>
                          <template v-else>{{ node.text }}</template>
                        </template>
                      </p>
                      <component :is="block.kind" v-else>
                        <li v-for="(item, ii) in block.items" :key="ii">
                          <template v-for="(node, ni) in item" :key="ni">
                            <strong v-if="node.kind === 'strong'"><template v-for="(child, ci) in node.children" :key="ci"><button v-if="child.kind === 'cite'" type="button" class="g-cite" @click="openCite(msg, child.n)">{{ child.n }}</button><template v-else-if="child.kind === 'text'">{{ child.text }}</template></template></strong>
                            <button v-else-if="node.kind === 'cite'" type="button" class="g-cite" @click="openCite(msg, node.n)">{{ node.n }}</button>
                            <template v-else>{{ node.text }}</template>
                          </template>
                        </li>
                      </component>
                    </template>
                  </div>

                  <div v-if="msg.metadata" class="g-telemetry">
                    <span class="g-tag" :class="msg.metadata.is_grounded ? 'g-tag--ok' : 'g-tag--warn'">
                      <GIcon :name="msg.metadata.is_grounded ? 'shield-check' : 'alert'" :size="13" />
                      {{ msg.metadata.is_grounded ? ui.grounded : ui.abstained }}
                    </span>
                    <span class="g-signal" :data-bars="bandBars(msg.metadata)" :title="`${ui.retrieval}: ${bandLabel(msg.metadata)}`">
                      <span class="g-signal-bars" aria-hidden="true"><i /><i /><i /></span>
                      {{ ui.retrieval }} · <strong>{{ bandLabel(msg.metadata) }}</strong>
                    </span>
                    <span class="g-meta">{{ ui.mode }} <code>{{ msg.metadata.runtime_mode }}</code></span>
                    <span v-if="translationTag(msg.metadata)" class="g-tag" :class="translationTag(msg.metadata)!.tone">
                      <GIcon :name="translationTag(msg.metadata)!.icon" :size="12" />{{ translationTag(msg.metadata)!.text }}
                    </span>
                    <span class="g-meta">{{ ui.trace }} <code>{{ msg.metadata.trace_id.slice(0, 12) }}</code></span>
                  </div>

                  <div v-if="msg.sources?.length" class="g-sources">
                    <div class="g-eyebrow">{{ ui.sources }}</div>
                    <div class="g-source-list">
                      <button
                        v-for="(src, si) in msg.sources"
                        :key="`${src.document_id}-${src.locator ?? ''}`"
                        type="button"
                        class="g-source"
                        :class="{ 'is-active': rail.active?.document_id === src.document_id && rail.active?.locator === src.locator }"
                        @click="inspectSource(src)"
                      >
                        <span class="g-source-n">{{ si + 1 }}</span>
                        <span class="g-source-name">{{ src.document_name }}</span>
                        <code v-if="src.locator" class="g-source-loc">{{ src.locator }}</code>
                      </button>
                    </div>
                  </div>
                </div>
              </template>
            </li>
          </ol>
        </div>

        <p v-if="errorMsg" class="g-chat-error" role="alert"><GIcon name="alert" :size="15" /> {{ errorMsg }}</p>

        <form class="g-composer" @submit.prevent="sendPrompt()">
          <div class="g-composer-box">
            <textarea
              ref="composer"
              v-model="input"
              rows="1"
              class="g-composer-input"
              :placeholder="placeholder ?? 'Ask a grounded municipal question…'"
              :aria-label="ui.queryRole"
              :disabled="busy"
              @keydown="onComposerKey"
              @input="autosize"
            />
            <button type="submit" class="g-btn g-btn--primary g-composer-send" :disabled="busy || !input.trim()">
              <span v-if="busy" class="g-spin" aria-hidden="true" />
              <GIcon v-else name="arrow-up" :size="16" :stroke="2" />
              <span class="g-hide-xs">{{ ui.ask }}</span>
            </button>
          </div>
          <div class="g-composer-foot">
            <span class="g-hide-xs">{{ ui.composerHint }}</span>
            <span v-if="footerNote" class="g-composer-note">{{ footerNote }}</span>
          </div>
        </form>
      </div>

      <aside v-if="rail.open" class="g-chat-rail" :aria-label="ui.sourceViewerLabel">
        <header class="g-rail-head">
          <button v-if="rail.active" type="button" class="g-btn g-btn--ghost g-btn--icon g-btn--sm" :aria-label="ui.sources" @click="backToList">
            <GIcon name="chevron-left" :size="16" />
          </button>
          <div class="g-rail-head-text">
            <div class="g-eyebrow">{{ ui.sourceViewerLabel }}</div>
            <div class="g-rail-title">{{ rail.payload?.document_name ?? rail.active?.document_name ?? ui.evidence }}</div>
          </div>
          <button type="button" class="g-btn g-btn--ghost g-btn--icon g-btn--sm" :aria-label="ui.close" @click="rail.open = false">
            <GIcon name="x" :size="16" />
          </button>
        </header>

        <div class="g-rail-body">
          <template v-if="!rail.active">
            <p v-if="allSources.length === 0" class="g-rail-empty">{{ ui.evidenceEmpty }}</p>
            <button
              v-for="src in allSources"
              :key="`${src.document_id}-${src.locator ?? ''}`"
              type="button"
              class="g-rail-item"
              @click="inspectSource(src)"
            >
              <span class="g-rail-item-name">{{ src.document_name }}</span>
              <span class="g-rail-item-meta">
                <code v-if="src.locator">{{ src.locator }}</code>
                <span class="g-score" :title="`score ${src.score.toFixed(2)}`"><i :style="{ width: `${Math.round(Math.min(1, src.score) * 100)}%` }" /></span>
              </span>
              <span v-if="src.categoryLabels?.length" class="g-rail-item-tags">
                <span v-for="c in src.categoryLabels" :key="c" class="g-tag g-tag--mono">{{ c }}</span>
              </span>
            </button>
          </template>

          <template v-else>
            <div v-if="rail.loading" class="g-reader-loading" role="status">
              <span class="g-skel" /><span class="g-skel" /><span class="g-skel g-skel--short" />
              <span class="g-sr-only">{{ ui.loadingSource }}</span>
            </div>
            <p v-else-if="rail.error" class="g-chat-error" role="alert">{{ rail.error }}</p>
            <template v-else-if="rail.payload">
              <div class="g-reader-meta">
                <span class="g-tag g-tag--mono">{{ rail.payload.document_id }}</span>
                <span class="g-tag">{{ ui.originalLanguage }} · {{ rail.payload.original_language.toUpperCase() }}</span>
              </div>
              <SegmentedControl v-model="readerMode" :options="readerOptions" size="sm" block :aria-label="ui.sourceViewerLabel" />
              <article
                v-for="chunk in rail.payload.chunks"
                :key="chunk.locator"
                class="g-reader-chunk"
                :class="{ 'is-cited': chunk.locator === rail.active.locator }"
              >
                <header class="g-reader-chunk-head">
                  <code>{{ chunk.locator }}</code>
                  <span v-if="chunk.locator === rail.active.locator" class="g-tag g-tag--accent">{{ ui.citedPassage }}</span>
                </header>
                <div v-if="readerMode !== 'original'" class="g-reader-pane">
                  <div class="g-reader-pane-label">{{ ui.englishSsot }}</div>
                  <p>{{ chunk.text }}</p>
                </div>
                <div v-if="readerMode !== 'ssot' && chunk.original_text && chunk.original_text !== chunk.text" class="g-reader-pane g-reader-pane--orig" :lang="rail.payload.original_language">
                  <div class="g-reader-pane-label">{{ ui.original }} · {{ rail.payload.original_language.toUpperCase() }}</div>
                  <p>{{ chunk.original_text }}</p>
                </div>
                <div v-else-if="readerMode === 'original'" class="g-reader-pane">
                  <div class="g-reader-pane-label">{{ ui.original }} · {{ rail.payload.original_language.toUpperCase() }}</div>
                  <p>{{ chunk.original_text || chunk.text }}</p>
                </div>
              </article>
            </template>
          </template>
        </div>
      </aside>
    </div>
  </section>
</template>
