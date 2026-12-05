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
  const assistantMsg: DisplayMessage = { role: "assistant", content: "" };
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
  <section class="genie-card" aria-label="GENIE.AI Grounded Chat">
    <div v-if="suggestedPrompts && suggestedPrompts.length && messages.length === 0" class="prompt-row">
      <button
        v-for="prompt in suggestedPrompts"
        :key="prompt"
        type="button"
        class="genie-chip"
        @click="sendPrompt(prompt)"
      >
        {{ prompt }}
      </button>
    </div>

    <div class="chat-feed" role="log" aria-live="polite">
      <div v-for="(msg, idx) in messages" :key="idx" class="chat-item" :class="msg.role">
        <div class="chat-role">{{ msg.role === "user" ? ui.queryRole : ui.assistantRole }}</div>
        <div class="chat-body">{{ msg.content }}</div>

        <div v-if="msg.metadata" class="meta-row">
          <span class="genie-badge" :class="msg.metadata.is_grounded ? 'genie-badge-grounded' : 'genie-badge-abstained'">
            {{ msg.metadata.is_grounded ? ui.grounded : ui.abstained }}
          </span>
          <span class="meta-item">
            {{ ui.retrieval }}: {{ retrievalBandLabel(msg.metadata) }}
          </span>
          <span class="meta-item">{{ ui.mode }}: {{ msg.metadata.runtime_mode }}</span>
          <span
            v-if="msg.metadata.translation_status && msg.metadata.translation_status !== 'ok'"
            class="genie-badge genie-badge-abstained"
          >
            {{ ui.translation }}: {{ msg.metadata.translation_status }}
          </span>
          <span class="meta-item">{{ ui.trace }}: {{ msg.metadata.trace_id.slice(0, 12) }}</span>
        </div>

        <div v-if="msg.sources && msg.sources.length" class="sources-row">
          <button
            v-for="src in msg.sources"
            :key="`${src.document_id}-${src.locator ?? ''}`"
            type="button"
            class="genie-chip"
            @click="inspectSource(src)"
          >
            {{ src.document_name }}<span v-if="src.locator"> ({{ src.locator }})</span>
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
        <strong>{{ inspectingSource.document_name }}</strong>
        <span>{{ ui.originalLanguage }}: {{ inspectingSource.original_language }}</span>
        <button type="button" class="genie-btn-secondary" @click="inspectingSource = null">{{ ui.close }}</button>
      </div>
      <div v-for="chunk in inspectingSource.chunks" :key="chunk.locator" class="source-chunk">
        <div class="chunk-locator">{{ chunk.locator }}</div>
        <p><strong>{{ ui.englishSsot }}:</strong> {{ chunk.text }}</p>
        <p v-if="chunk.original_text !== chunk.text">
          <strong>{{ ui.original }} ({{ inspectingSource.original_language }}):</strong> {{ chunk.original_text }}
        </p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.prompt-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.chat-feed {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 460px;
  overflow-y: auto;
  margin-bottom: 12px;
}
.chat-item {
  border: 1px solid var(--genie-border);
  border-radius: 8px;
  padding: 12px;
}
.chat-item.user {
  background: var(--genie-surface-alt);
}
.chat-item.assistant {
  background: var(--genie-surface);
}
.chat-role {
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--genie-text-muted);
  margin-bottom: 4px;
}
.chat-body {
  white-space: pre-wrap;
}
.meta-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
  font-size: 0.84rem;
  color: var(--genie-text-muted);
}
.sources-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.chat-form {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.chat-input {
  flex: 1 1 200px;
  min-width: 0;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--genie-border);
  font-size: 1rem;
}
.chat-footer-note {
  margin: 8px 0 0;
  font-size: 0.84rem;
  color: var(--genie-text-muted);
}
.source-drawer {
  margin-top: 14px;
  border-top: 2px solid var(--genie-primary);
  padding-top: 12px;
}
.source-drawer-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}
.source-chunk {
  background: var(--genie-surface-alt);
  border-radius: 8px;
  padding: 10px;
  margin-bottom: 8px;
}
.chunk-locator {
  font-family: var(--genie-mono);
  font-size: 0.82rem;
  color: var(--genie-primary);
  margin-bottom: 4px;
}
</style>
