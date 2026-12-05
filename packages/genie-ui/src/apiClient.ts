// SPDX-License-Identifier: Apache-2.0

export interface SourceDocumentChip {
  document_id: string;
  document_name: string;
  url: string;
  categoryLabels: string[];
  serviceLabels: string[];
  score: number;
  locator?: string;
}

export interface ChatMetadata {
  retrieval_confidence_score: number;
  retrieval_quality_band?: "high" | "moderate" | "low" | "none" | string;
  confidence_score: number;
  is_grounded: boolean;
  query_translation_status: string;
  translation_status?: string;
  runtime_mode: string;
  trace_id: string;
  source_documents: SourceDocumentChip[];
}

export interface ChatTurnResult {
  text: string;
  source_documents: SourceDocumentChip[];
  metadata: ChatMetadata | null;
}

export class HttpError extends Error {
  constructor(
    public readonly status: number,
    public readonly body: string,
  ) {
    super(`HTTP ${status}: ${body}`);
    this.name = "HttpError";
  }

  get detail(): string {
    try {
      const parsed = JSON.parse(this.body) as { detail?: unknown; error?: unknown; message?: unknown };
      const raw = parsed.detail ?? parsed.error ?? parsed.message;
      if (typeof raw === "string") return raw;
      if (raw !== undefined) return JSON.stringify(raw);
    } catch {
      // body was not JSON; fall through to the raw text
    }
    return this.body;
  }
}

export interface ChatLabels {
  queryRole: string;
  assistantRole: string;
  grounded: string;
  abstained: string;
  retrieval: string;
  mode: string;
  translation: string;
  trace: string;
  ask: string;
  retrieving: string;
  sourceViewerLabel: string;
  originalLanguage: string;
  englishSsot: string;
  original: string;
  close: string;
  bandHigh: string;
  bandModerate: string;
  bandLow: string;
  bandNone?: string;
  sources?: string;
  evidence?: string;
  evidenceEmpty?: string;
  newChat?: string;
  composerHint?: string;
  readerBoth?: string;
  loadingSource?: string;
  citedPassage?: string;
  emptyTitle?: string;
  streaming?: string;
  translationNative?: string;
  translationOffline?: string;
  translationFailed?: string;
  translationRefused?: string;
}

export class GenieBffClient {
  private token: string | null = null;

  constructor(public readonly baseUrl: string) {}

  setToken(token: string | null): void {
    this.token = token;
  }

  getToken(): string | null {
    return this.token;
  }

  headers(extra: Record<string, string> = {}): Record<string, string> {
    const out: Record<string, string> = { ...extra };
    if (this.token) {
      out.Authorization = `Bearer ${this.token}`;
    }
    return out;
  }

  async getJson<T>(path: string, extraHeaders: Record<string, string> = {}): Promise<T> {
    const resp = await fetch(`${this.baseUrl}${path}`, {
      headers: this.headers(extraHeaders),
    });
    if (!resp.ok) {
      throw new HttpError(resp.status, await resp.text());
    }
    return (await resp.json()) as T;
  }

  async postJson<T>(path: string, body: unknown, extraHeaders: Record<string, string> = {}): Promise<T> {
    const resp = await fetch(`${this.baseUrl}${path}`, {
      method: "POST",
      headers: this.headers({ "content-type": "application/json", ...extraHeaders }),
      body: JSON.stringify(body),
    });
    if (!resp.ok) {
      throw new HttpError(resp.status, await resp.text());
    }
    return (await resp.json()) as T;
  }

  async patchJson<T>(path: string, body: unknown, extraHeaders: Record<string, string> = {}): Promise<T> {
    const resp = await fetch(`${this.baseUrl}${path}`, {
      method: "PATCH",
      headers: this.headers({ "content-type": "application/json", ...extraHeaders }),
      body: JSON.stringify(body),
    });
    if (!resp.ok) {
      throw new HttpError(resp.status, await resp.text());
    }
    return (await resp.json()) as T;
  }

  async download(path: string, filename: string, extraHeaders: Record<string, string> = {}): Promise<void> {
    const resp = await fetch(`${this.baseUrl}${path}`, { headers: this.headers(extraHeaders) });
    if (!resp.ok) {
      throw new HttpError(resp.status, await resp.text());
    }
    const url = URL.createObjectURL(await resp.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async postForm<T>(path: string, form: FormData): Promise<T> {
    const resp = await fetch(`${this.baseUrl}${path}`, { method: "POST", headers: this.headers(), body: form });
    if (!resp.ok) {
      throw new HttpError(resp.status, await resp.text());
    }
    return (await resp.json()) as T;
  }

  async mintDevToken(role: string, name?: string): Promise<{ access_token: string; roles: string[]; name: string }> {
    const res = await this.postJson<{ access_token: string; roles: string[]; name: string }>("/api/dev/token", {
      roles: [role],
      name,
    });
    this.setToken(res.access_token);
    return res;
  }

  async authenticateWithBearer(
    token: string,
  ): Promise<{ sub: string; name: string; roles: string[]; city_scope?: string }> {
    const trimmed = token.trim().replace(/^Bearer\s+/i, "");
    if (!trimmed) {
      throw new Error("Enter a valid OIDC Bearer JWT access token.");
    }
    this.setToken(trimmed);
    try {
      return await this.getJson<{ sub: string; name: string; roles: string[]; city_scope?: string }>("/api/me/context");
    } catch (err) {
      this.setToken(null);
      throw err;
    }
  }

  async streamChat(
    params: {
      messages: Array<{ role: "user" | "assistant"; content: string }>;
      language: string;
      categoryLabels?: string[];
      stickyGraphs?: string[];
      profileId?: string;
      extraHeaders?: Record<string, string>;
    },
    onDelta: (delta: string) => void,
  ): Promise<ChatTurnResult> {
    const resp = await fetch(`${this.baseUrl}/api/chat`, {
      method: "POST",
      headers: this.headers({ "content-type": "application/json", ...params.extraHeaders }),
      body: JSON.stringify({
        messages: params.messages,
        language: params.language,
        stream: true,
        context: {
          language: params.language,
          categoryLabels: params.categoryLabels,
          sticky_graph_names: params.stickyGraphs,
          profile_id: params.profileId,
        },
      }),
    });

    if (!resp.ok || !resp.body) {
      throw new HttpError(resp.status, await resp.text());
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let fullText = "";
    let sources: SourceDocumentChip[] = [];
    let metadata: ChatMetadata | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const line = frame.trim();
        if (!line.startsWith("data:")) continue;
        const raw = line.slice(5).trim();
        if (raw === "[DONE]") continue;
        const parsed = JSON.parse(raw) as Record<string, unknown>;
        if (typeof parsed.text === "string") {
          fullText += parsed.text;
          onDelta(parsed.text);
        } else if (parsed.type === "chunk" && typeof parsed.content === "string") {
          fullText += parsed.content;
          onDelta(parsed.content);
        } else if (parsed.type === "metadata") {
          metadata = parsed.metadata as ChatMetadata;
          sources = (parsed.source_documents as SourceDocumentChip[]) ?? [];
        }
      }
    }

    return { text: fullText, source_documents: sources, metadata };
  }
}
