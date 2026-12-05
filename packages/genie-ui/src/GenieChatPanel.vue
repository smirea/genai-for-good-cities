<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed, ref } from "vue";
import type { ChatLabels, ChatMetadata, GenieBffClient, SourceDocumentChip } from "./apiClient.ts";

const DEFAULT_LABELS: ChatLabels = {
  queryRole: "Query",
  assistantRole: "GENIE.AI Assistant",
  grounded: "Grounded",
  abstained: "Abstained / Clarification",
  retrieval: "Retrieval",
  mode: "Mode",
  translation: "Translation",
  trace: "Trace",
  ask: "Ask",
  retrieving: "Retrieving...",
  sourceViewerLabel: "Source Evidence Viewer",
  originalLanguage: "Original language",
  englishSsot: "English SSOT",
  original: "Original",
  close: "Close",
  bandHigh: "high",
  bandModerate: "moderate",
  bandLow: "low",
  bandNone: "none",
};

interface DisplayMessage {
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
  sources?: SourceDocumentChip[];
  metadata?: ChatMetadata | null;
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
}>();

const ui = computed<ChatLabels>(() => ({
  ...DEFAULT_LABELS,
  ...props.labels,
}));

function retrievalBandLabel(meta: ChatMetadata): string {
  const band =
    meta.retrieval_quality_band ??
    (meta.confidence_score >= 0.72 ? "high" : meta.confidence_score >= 0.45 ? "moderate" : "low");
  if (band === "none") return ui.value.bandNone ?? "none";
  if (band === "high") return ui.value.bandHigh;
  if (band === "moderate") return ui.value.bandModerate;
  return ui.value.bandLow;
}

const input = ref("");
const busy = ref(false);
const errorMsg = ref("");
const messages = ref<DisplayMessage[]>([]);
const inspectingSource = ref<{
  document_id: string;
  document_name: string;
  original_language: string;
  chunks: Array<{ locator: string; text: string; original_text: string }>;
} | null>(null);

async function sendPrompt(text?: string) {
  const query = (text ?? input.value).trim();
  if (!query || busy.value) return;
  input.value = "";
  errorMsg.value = "";
  busy.value = true;

  const history = messages.value.map((m) => ({ role: m.role, content: m.content }));
  messages.value.push({ role: "user", content: query });
  const assistantMsg: DisplayMessage = { role: "assistant", content: "", streaming: true };
  messages.value.push(assistantMsg);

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
      },
    );
    assistantMsg.streaming = false;
    assistantMsg.sources = result.source_documents;
    assistantMsg.metadata = result.metadata;
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : String(err);
    messages.value.pop();
  } finally {
    busy.value = false;
  }
}

async function inspectSource(chip: SourceDocumentChip) {
  errorMsg.value = "";
  try {
    const q = chip.locator ? `?locator=${encodeURIComponent(chip.locator)}` : "";
    inspectingSource.value = await props.client.getJson(
      `/api/documents/${encodeURIComponent(chip.document_id)}/source${q}`,
      props.extraHeaders ?? {},
    );
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : String(err);
  }
}

defineExpose({ sendPrompt });
</script>

<template>
  <section class="genie-card chat-shell" aria-label="GENIE.AI Grounded Chat">
    <div v-if="suggestedPrompts && suggestedPrompts.length && messages.length === 0" class="prompt-empty-state">
      <div class="prompt-empty-head">
        <span class="ai-avatar" aria-hidden="true">AI</span>
        <div>
          <strong class="prompt-title">{{ ui.assistantRole }}</strong>
          <p class="prompt-sub">{{ placeholder ?? "Ask a grounded municipal question..." }}</p>
        </div>
      </div>
      <div class="prompt-row">
        <button
          v-for="prompt in suggestedPrompts"
          :key="prompt"
          type="button"
          class="prompt-card"
          @click="sendPrompt(prompt)"
        >
          <span class="prompt-arrow" aria-hidden="true">→</span>
          <span>{{ prompt }}</span>
        </button>
      </div>
    </div>

    <div v-if="messages.length > 0" class="chat-feed" role="log" aria-live="polite">
      <div v-for="(msg, idx) in messages" :key="idx" class="chat-item" :class="msg.role">
        <div class="chat-role">
          <span v-if="msg.role === 'assistant'" class="ai-avatar-sm" aria-hidden="true">AI</span>
          <span>{{ msg.role === "user" ? ui.queryRole : ui.assistantRole }}</span>
        </div>
        <div v-if="msg.streaming && !msg.content" class="typing-dots" aria-label="Retrieving grounded evidence">
          <span /><span /><span />
        </div>
        <div v-else class="chat-body">{{ msg.content }}</div>

        <div v-if="msg.metadata" class="meta-row">
          <span class="genie-badge" :class="msg.metadata.is_grounded ? 'genie-badge-grounded' : 'genie-badge-abstained'">
            {{ msg.metadata.is_grounded ? ui.grounded : ui.abstained }}
          </span>
          <span class="meta-pill">{{ ui.retrieval }}: <strong>{{ retrievalBandLabel(msg.metadata) }}</strong></span>
          <span class="meta-pill">{{ ui.mode }}: <code>{{ msg.metadata.runtime_mode }}</code></span>
          <span
            v-if="msg.metadata.translation_status && msg.metadata.translation_status !== 'ok'"
            class="genie-badge genie-badge-abstained"
          >
            {{ ui.translation }}: {{ msg.metadata.translation_status }}
          </span>
          <span class="meta-pill">{{ ui.trace }}: <code>{{ msg.metadata.trace_id.slice(0, 12) }}</code></span>
        </div>

        <div v-if="msg.sources && msg.sources.length" class="sources-row">
          <button
            v-for="src in msg.sources"
            :key="`${src.document_id}-${src.locator ?? ''}`"
            type="button"
            class="genie-chip source-chip"
            @click="inspectSource(src)"
          >
            <svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path d="M4 2h5.5L13 5.5V14H4V2z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" />
              <path d="M9 2v4h4" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" />
            </svg>
            <span>{{ src.document_name }}<span v-if="src.locator"> ({{ src.locator }})</span></span>
          </button>
        </div>
      </div>
    </div>

    <p v-if="errorMsg" class="genie-badge genie-badge-danger" role="alert">{{ errorMsg }}</p>

    <form class="chat-form" @submit.prevent="sendPrompt()">
      <input
        v-model="input"
        type="text"
        class="chat-input"
        :placeholder="placeholder ?? 'Ask a grounded municipal question...'"
        :disabled="busy"
        :aria-label="ui.queryRole"
      />
      <button type="submit" class="genie-btn" :disabled="busy || !input.trim()">
        {{ busy ? ui.retrieving : ui.ask }}
      </button>
    </form>

    <p v-if="footerNote" class="chat-footer-note">{{ footerNote }}</p>

    <div v-if="inspectingSource" class="source-drawer" role="region" :aria-label="ui.sourceViewerLabel">
      <div class="source-drawer-head">
        <div>
          <strong>{{ inspectingSource.document_name }}</strong>
          <span class="source-lang-tag">{{ ui.originalLanguage }}: {{ inspectingSource.original_language }}</span>
        </div>
        <button type="button" class="genie-btn-secondary" @click="inspectingSource = null">{{ ui.close }}</button>
      </div>
      <div v-for="chunk in inspectingSource.chunks" :key="chunk.locator" class="source-chunk">
        <div class="chunk-locator">{{ chunk.locator }}</div>
        <p><strong>{{ ui.englishSsot }}:</strong> {{ chunk.text }}</p>
        <p v-if="chunk.original_text !== chunk.text" class="source-orig">
          <strong>{{ ui.original }} ({{ inspectingSource.original_language }}):</strong> {{ chunk.original_text }}
        </p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.chat-shell {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.prompt-empty-state {
  background: linear-gradient(180deg, var(--genie-surface-alt) 0%, #ffffff 100%);
  border: 1px solid var(--genie-border-soft);
  border-radius: 12px;
  padding: 16px;
}

.prompt-empty-head {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.ai-avatar {
  width: 36px;
  height: 36px;
  flex: 0 0 auto;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--genie-hero-from) 0%, var(--genie-primary) 100%);
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.04em;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 10px rgba(15, 23, 42, 0.18);
}

.ai-avatar-sm {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: linear-gradient(135deg, var(--genie-hero-from) 0%, var(--genie-primary) 100%);
  color: #ffffff;
  font-size: 0.65rem;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.prompt-title {
  display: block;
  font-size: 0.96rem;
  color: var(--genie-text);
}

.prompt-sub {
  margin: 2px 0 0;
  font-size: 0.85rem;
  color: var(--genie-text-muted);
}

.prompt-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 9px;
}

.prompt-card {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  text-align: left;
  background: #ffffff;
  border: 1px solid var(--genie-border-soft);
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 0.86rem;
  font-weight: 500;
  line-height: 1.4;
  color: var(--genie-text);
  cursor: pointer;
  transition: border-color 0.16s ease, transform 0.14s ease, box-shadow 0.16s ease, background 0.16s ease;
}

.prompt-card:hover {
  border-color: var(--genie-primary);
  background: var(--genie-primary-soft);
  transform: translateY(-1px);
  box-shadow: 0 3px 10px rgba(15, 23, 42, 0.07);
}

.prompt-arrow {
  color: var(--genie-primary);
  font-weight: 700;
  flex: 0 0 auto;
}

.chat-feed {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 480px;
  overflow-y: auto;
  padding-right: 4px;
}

.chat-item {
  border-radius: 12px;
  padding: 13px 15px;
  animation: genieFadeUp 0.22s ease both;
}

.chat-item.user {
  align-self: flex-end;
  max-width: 86%;
  background: linear-gradient(135deg, var(--genie-hero-from) 0%, var(--genie-hero-to) 100%);
  color: #f8fafc;
  border: none;
  box-shadow: 0 3px 10px rgba(15, 23, 42, 0.14);
}

.chat-item.user .chat-role {
  color: #bae6fd;
}

.chat-item.assistant {
  background: var(--genie-surface-alt);
  border: 1px solid var(--genie-border-soft);
  color: var(--genie-text);
}

.chat-role {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 0.78rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--genie-text-muted);
  margin-bottom: 6px;
}

.chat-body {
  white-space: pre-wrap;
  line-height: 1.58;
}

.typing-dots {
  display: inline-flex;
  gap: 5px;
  padding: 6px 2px;
}

.typing-dots span {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--genie-primary);
  animation: typingBounce 1.1s infinite ease-in-out;
}

.typing-dots span:nth-child(2) {
  animation-delay: 0.18s;
}

.typing-dots span:nth-child(3) {
  animation-delay: 0.36s;
}

@keyframes typingBounce {
  0%,
  80%,
  100% {
    opacity: 0.3;
    transform: translateY(0);
  }
  40% {
    opacity: 1;
    transform: translateY(-4px);
  }
}

.meta-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--genie-border-soft);
  font-size: 0.8rem;
  color: var(--genie-text-muted);
}

.meta-pill {
  background: #ffffff;
  border: 1px solid var(--genie-border-soft);
  border-radius: 999px;
  padding: 2px 9px;
  font-size: 0.77rem;
}

.sources-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 9px;
}

.source-chip {
  font-size: 0.8rem;
  padding: 4px 10px;
}

.chat-form {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chat-input {
  flex: 1 1 220px;
  min-width: 0;
  padding: 11px 14px;
  border-radius: 10px;
  border: 1.5px solid var(--genie-border);
  background: #ffffff;
  color: var(--genie-text);
  font-size: 0.96rem;
}

.chat-footer-note {
  margin: 0;
  font-size: 0.81rem;
  color: var(--genie-text-muted);
}

.source-drawer {
  margin-top: 4px;
  background: var(--genie-surface-alt);
  border: 1px solid var(--genie-border);
  border-left: 4px solid var(--genie-primary);
  border-radius: 12px;
  padding: 14px 16px;
  animation: genieFadeUp 0.2s ease both;
}

.source-drawer-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.source-lang-tag {
  margin-left: 10px;
  font-size: 0.8rem;
  color: var(--genie-text-muted);
  background: #ffffff;
  border: 1px solid var(--genie-border-soft);
  border-radius: 999px;
  padding: 2px 9px;
}

.source-chunk {
  background: #ffffff;
  border: 1px solid var(--genie-border-soft);
  border-radius: 10px;
  padding: 11px 13px;
  margin-bottom: 8px;
}

.source-chunk p {
  margin: 4px 0;
  font-size: 0.9rem;
}

.source-orig {
  color: var(--genie-text-muted);
}

.chunk-locator {
  font-family: var(--genie-mono);
  font-size: 0.79rem;
  font-weight: 700;
  color: var(--genie-primary);
  margin-bottom: 4px;
}
</style>
