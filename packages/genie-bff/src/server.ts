// SPDX-License-Identifier: Apache-2.0
import { createRemoteJWKSet, jwtVerify, SignJWT } from "jose";
import type { CityManifest } from "./manifest.ts";

export interface BffActor {
  sub: string;
  name: string;
  roles: string[];
  city_scope: string;
  auth_mode: "keycloak" | "dev-jwt" | "anonymous";
  bearer_token?: string;
}

export interface BffOptions {
  opeaUrl?: string;
  hostname?: string;
  port?: number;
  authMode?: "dev" | "keycloak";
  devSecret?: string;
  keycloakInternalUrl?: string;
  keycloakIssuerUrl?: string;
  keycloakRealm?: string;
  fetchImpl?: (input: string | URL | Request, init?: RequestInit) => Promise<Response>;
}

const DEFAULT_DEV_SECRET = "genie-local-dev-secret-change-in-prod";

function randomHex(bytes: number): string {
  const arr = new Uint8Array(bytes);
  crypto.getRandomValues(arr);
  return Array.from(arr, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function ensureTraceparent(incoming: string | null): { traceparent: string; traceId: string } {
  if (incoming) {
    const parts = incoming.trim().split("-");
    if (parts.length === 4 && parts[1]?.length === 32 && parts[2]?.length === 16) {
      return { traceparent: incoming.trim(), traceId: parts[1] };
    }
  }
  const traceId = randomHex(16);
  const spanId = randomHex(8);
  return { traceparent: `00-${traceId}-${spanId}-01`, traceId };
}

function corsHeaders(): Record<string, string> {
  return {
    "access-control-allow-origin": "*",
    "access-control-allow-methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
    "access-control-allow-headers": "authorization, content-type, traceparent, x-capability-token",
    "access-control-expose-headers": "x-trace-id, content-disposition",
  };
}

function jsonResponse(body: unknown, status = 200, extraHeaders: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      ...corsHeaders(),
      ...extraHeaders,
    },
  });
}

async function readJsonObject(req: Request, traceId: string): Promise<Record<string, unknown> | Response> {
  try {
    const parsed: unknown = await req.json();
    if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
      return jsonResponse({ detail: "INVALID_JSON_OBJECT" }, 400, { "x-trace-id": traceId });
    }
    return parsed as Record<string, unknown>;
  } catch {
    return jsonResponse({ detail: "INVALID_JSON_BODY" }, 400, { "x-trace-id": traceId });
  }
}

export function createBffHandler(manifest: CityManifest, options: BffOptions = {}) {
  const opeaUrl = (options.opeaUrl ?? process.env.GENIE_OPEA_URL ?? `http://127.0.0.1:${manifest.ports.opea}`).replace(
    /\/+$/,
    "",
  );
  const rawAuthMode = (options.authMode ?? process.env.GENIE_AUTH_MODE ?? "").trim().toLowerCase();
  if (rawAuthMode !== "dev" && rawAuthMode !== "keycloak") {
    throw new Error(
      `GENIE_AUTH_MODE must be explicitly set to 'keycloak' or 'dev' (got '${rawAuthMode || "<unset>"}'). Refusing implicit dev auth.`,
    );
  }
  const authMode: "dev" | "keycloak" = rawAuthMode;
  const rawDevSecret = options.devSecret ?? process.env.GENIE_DEV_JWT_SECRET ?? "";
  if (authMode === "keycloak" && rawDevSecret === DEFAULT_DEV_SECRET) {
    throw new Error("Default dev JWT secret must not be configured in keycloak mode.");
  }
  if (authMode === "dev" && !rawDevSecret && process.env.NODE_ENV === "production") {
    throw new Error("GENIE_DEV_JWT_SECRET must be set explicitly when NODE_ENV=production.");
  }
  const devSecretBytes = new TextEncoder().encode(rawDevSecret || DEFAULT_DEV_SECRET);
  const keycloakUrl = (options.keycloakInternalUrl ?? process.env.KEYCLOAK_INTERNAL_URL ?? "").replace(/\/+$/, "");
  const keycloakRealm = options.keycloakRealm ?? process.env.KEYCLOAK_REALM ?? "genie-cities";
  const keycloakIssuerUrl = (
    options.keycloakIssuerUrl ??
    process.env.KEYCLOAK_ISSUER_URL ??
    (keycloakUrl ? `${keycloakUrl}/realms/${keycloakRealm}` : "")
  ).replace(/\/+$/, "");
  if (authMode === "keycloak" && !keycloakUrl) {
    throw new Error("KEYCLOAK_INTERNAL_URL is required when GENIE_AUTH_MODE=keycloak.");
  }
  const fetcher = options.fetchImpl ?? fetch;

  let jwks: ReturnType<typeof createRemoteJWKSet> | null = null;

  async function authenticate(req: Request, allowAnonymous: boolean): Promise<BffActor | Response> {
    const authHeader = req.headers.get("authorization");
    if (!authHeader || !authHeader.toLowerCase().startsWith("bearer ")) {
      if (allowAnonymous) {
        return {
          sub: "anonymous",
          name: "Public Visitor",
          roles: ["public_visitor"],
          city_scope: manifest.city_id,
          auth_mode: "anonymous",
        };
      }
      return jsonResponse({ detail: "UNAUTHENTICATED" }, 401);
    }

    const token = authHeader.slice(7).trim();
    if (!token) {
      return jsonResponse({ detail: "TOKEN_INVALID" }, 401);
    }

    try {
      let payload: Record<string, unknown>;
      if (authMode === "keycloak") {
        if (!keycloakUrl) {
          return jsonResponse({ detail: "KEYCLOAK_INTERNAL_URL_MISSING" }, 500);
        }
        if (!jwks) {
          jwks = createRemoteJWKSet(new URL(`${keycloakUrl}/realms/${keycloakRealm}/protocol/openid-connect/certs`));
        }
        const verified = await jwtVerify(token, jwks, {
          issuer: keycloakIssuerUrl,
        });
        payload = verified.payload as Record<string, unknown>;
      } else {
        const verified = await jwtVerify(token, devSecretBytes);
        payload = verified.payload as Record<string, unknown>;
      }

      const cityScope = typeof payload.city_scope === "string" ? payload.city_scope.trim() : "";
      if (!cityScope || cityScope !== manifest.city_id) {
        return jsonResponse({ detail: "CITY_SCOPE_MISMATCH" }, 403);
      }
      const roles = new Set<string>();
      if (Array.isArray(payload.roles)) {
        for (const r of payload.roles) if (typeof r === "string") roles.add(r);
      }
      const realmAccess = payload.realm_access as { roles?: unknown } | undefined;
      if (realmAccess && Array.isArray(realmAccess.roles)) {
        for (const r of realmAccess.roles) if (typeof r === "string") roles.add(r);
      }

      return {
        sub: typeof payload.sub === "string" ? payload.sub : "unknown",
        name: typeof payload.name === "string" ? payload.name : "User",
        roles: [...roles],
        city_scope: cityScope,
        auth_mode: authMode === "keycloak" ? "keycloak" : "dev-jwt",
        bearer_token: token,
      };
    } catch {
      return jsonResponse({ detail: "TOKEN_INVALID" }, 401);
    }
  }

  function buildOkfCarrier() {
    const graphs =
      manifest.okf.mode === "hybrid"
        ? [manifest.okf.default_graph, ...manifest.okf.authorized_graphs.filter((g) => g !== manifest.okf.default_graph)]
        : manifest.okf.mode === "okf_only"
          ? [...manifest.okf.authorized_graphs]
          : [];
    return {
      mode: manifest.okf.mode,
      engaged: manifest.okf.mode !== "legacy" && graphs.length > 0,
      authorized_graph_names: graphs,
      exclude_legacy: manifest.okf.mode === "okf_only",
    };
  }

  function upstreamHeaders(req: Request, actor: BffActor, traceparent: string): Headers {
    const out = new Headers();
    out.set("traceparent", traceparent);
    if (actor.bearer_token) {
      out.set("authorization", `Bearer ${actor.bearer_token}`);
    } else if (actor.auth_mode === "anonymous") {
      // Public anonymous routes rely on OPEA allow_anonymous_chat or domain capability tokens.
    }
    const cap = req.headers.get("x-capability-token");
    if (cap) out.set("x-capability-token", cap);
    const ct = req.headers.get("content-type");
    if (ct) out.set("content-type", ct);
    return out;
  }

  return async function handle(req: Request): Promise<Response> {
    if (req.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders() });
    }

    const url = new URL(req.url);
    const { traceparent, traceId } = ensureTraceparent(req.headers.get("traceparent"));
    const allowAnon = manifest.access_mode === "public_with_staff_mode";

    if (url.pathname === "/api/health") {
      let opeaStatus: unknown = { status: "unreachable" };
      try {
        const up = await fetcher(`${opeaUrl}/health`, { headers: { traceparent } });
        opeaStatus = await up.json();
      } catch {
        opeaStatus = { status: "unreachable" };
      }
      return jsonResponse({ status: "ok", city_id: manifest.city_id, bff: true, upstream: opeaStatus }, 200, {
        "x-trace-id": traceId,
      });
    }

    if (url.pathname === "/api/manifest") {
      return jsonResponse(
        {
          ...manifest,
          auth_mode: authMode,
        },
        200,
        { "x-trace-id": traceId },
      );
    }

    if (url.pathname === "/api/dev/token" && req.method === "POST") {
      if (authMode !== "dev") {
        return jsonResponse({ detail: "DEV_TOKEN_DISABLED_IN_KEYCLOAK_MODE" }, 403);
      }
      const host = url.hostname.toLowerCase();
      const isLoopback = host === "127.0.0.1" || host === "localhost" || host === "::1";
      if (!isLoopback && process.env.GENIE_DEV_ALLOW_REMOTE_TOKEN !== "1") {
        return jsonResponse({ detail: "DEV_TOKEN_LOOPBACK_ONLY" }, 403);
      }
      const bodyOrErr = await readJsonObject(req, traceId);
      if (bodyOrErr instanceof Response) return bodyOrErr;
      const body = bodyOrErr as { sub?: unknown; name?: unknown; roles?: unknown };
      if (body.sub !== undefined && typeof body.sub !== "string") {
        return jsonResponse({ detail: "Field 'sub' must be a string." }, 400, { "x-trace-id": traceId });
      }
      if (body.name !== undefined && typeof body.name !== "string") {
        return jsonResponse({ detail: "Field 'name' must be a string." }, 400, { "x-trace-id": traceId });
      }
      const validRoleIds = new Set(manifest.roles.map((r) => r.id));
      const requestedRoles = Array.isArray(body.roles) ? body.roles : [];
      if (!requestedRoles.every((r): r is string => typeof r === "string")) {
        return jsonResponse({ detail: "Field 'roles' must be an array of strings." }, 400, { "x-trace-id": traceId });
      }
      const invalid = requestedRoles.filter((r) => !validRoleIds.has(r));
      if (requestedRoles.length === 0 || invalid.length > 0) {
        return jsonResponse(
          { detail: `Invalid roles: ${invalid.join(", ")}. Allowed: ${[...validRoleIds].join(", ")}` },
          400,
        );
      }
      const sub = ((body.sub as string | undefined) ?? `dev-${requestedRoles[0]}`).trim();
      const name = ((body.name as string | undefined) ?? manifest.roles.find((r) => r.id === requestedRoles[0])?.label ?? "Staff User").trim();
      const token = await new SignJWT({
        sub,
        name,
        roles: requestedRoles,
        city_scope: manifest.city_id,
      })
        .setProtectedHeader({ alg: "HS256" })
        .setIssuer("http://localhost:8080/realms/genie-ai")
        .setIssuedAt()
        .setExpirationTime("12h")
        .sign(devSecretBytes);
      return jsonResponse({ access_token: token, token_type: "Bearer", sub, name, roles: requestedRoles });
    }

    if (url.pathname === "/api/me/context") {
      const actor = await authenticate(req, allowAnon);
      if (actor instanceof Response) return actor;
      return jsonResponse(
        { sub: actor.sub, name: actor.name, roles: actor.roles, city_scope: actor.city_scope, emailVerified: true },
        200,
        { "x-trace-id": traceId },
      );
    }

    if (url.pathname === "/api/okf/retrieval-config") {
      const actor = await authenticate(req, allowAnon);
      if (actor instanceof Response) return actor;
      return jsonResponse(buildOkfCarrier(), 200, { "x-trace-id": traceId });
    }

    if (url.pathname === "/api/okf/authz/graphs") {
      const actor = await authenticate(req, allowAnon);
      if (actor instanceof Response) return actor;
      return jsonResponse({ graphs: buildOkfCarrier().authorized_graph_names }, 200, { "x-trace-id": traceId });
    }

    if (url.pathname === "/api/chat" && req.method === "POST") {
      const actor = await authenticate(req, allowAnon);
      if (actor instanceof Response) return actor;
      const bodyOrErr = await readJsonObject(req, traceId);
      if (bodyOrErr instanceof Response) return bodyOrErr;
      const body = bodyOrErr;
      const ctx = (body.context && typeof body.context === "object" ? { ...(body.context as Record<string, unknown>) } : {}) as Record<
        string,
        unknown
      >;
      const requestedLang =
        typeof ctx.language === "string"
          ? ctx.language
          : typeof body.language === "string"
            ? body.language
            : manifest.default_language;

      if (requestedLang !== "auto" && !manifest.supported_languages.includes(requestedLang.toLowerCase())) {
        return jsonResponse(
          {
            detail: `UNSUPPORTED_LANGUAGE: '${requestedLang}' is not enabled for ${manifest.display_name}. Supported: ${manifest.supported_languages.join(", ")}`,
          },
          400,
          { "x-trace-id": traceId },
        );
      }

      const carrier = buildOkfCarrier();
      if (carrier.engaged) {
        ctx.authorized_graph_names = carrier.authorized_graph_names;
        ctx.mode = carrier.mode;
        ctx.exclude_legacy = carrier.exclude_legacy;
      }
      if (manifest.okf.required_chat_labels && manifest.okf.required_chat_labels.length > 0) {
        const existing = Array.isArray(ctx.categoryLabels) ? (ctx.categoryLabels as string[]) : [];
        ctx.categoryLabels = [...new Set([...existing, ...manifest.okf.required_chat_labels])];
      }
      ctx.language = requestedLang;
      body.context = ctx;
      body.language = requestedLang;

      const upHeaders = upstreamHeaders(req, actor, traceparent);
      upHeaders.set("content-type", "application/json");
      const upResp = await fetcher(`${opeaUrl}/v1/chatqna`, {
        method: "POST",
        headers: upHeaders,
        body: JSON.stringify(body),
      });

      const respHeaders = new Headers(upResp.headers);
      for (const [k, v] of Object.entries(corsHeaders())) respHeaders.set(k, v);
      respHeaders.set("x-trace-id", traceId);
      return new Response(upResp.body, { status: upResp.status, headers: respHeaders });
    }

    if (url.pathname === "/api/translate/markdown" && req.method === "POST") {
      const actor = await authenticate(req, allowAnon);
      if (actor instanceof Response) return actor;
      const bodyOrErr = await readJsonObject(req, traceId);
      if (bodyOrErr instanceof Response) return bodyOrErr;
      const body = bodyOrErr;
      const srcLang = typeof body.source_language === "string" ? body.source_language.trim().toLowerCase() : "en";
      const tgtLang = typeof body.target_language === "string" ? body.target_language.trim().toLowerCase() : "en";
      const allowed = new Set([...manifest.supported_languages.map((l) => l.toLowerCase()), "en"]);
      if (!allowed.has(srcLang)) {
        return jsonResponse(
          { detail: `UNSUPPORTED_LANGUAGE: source_language '${srcLang}' is not enabled for ${manifest.display_name}.` },
          400,
          { "x-trace-id": traceId },
        );
      }
      if (!allowed.has(tgtLang)) {
        return jsonResponse(
          { detail: `UNSUPPORTED_LANGUAGE: target_language '${tgtLang}' is not enabled for ${manifest.display_name}.` },
          400,
          { "x-trace-id": traceId },
        );
      }
      const upHeaders = upstreamHeaders(req, actor, traceparent);
      upHeaders.set("content-type", "application/json");
      const upResp = await fetcher(`${opeaUrl}/v1/translate/markdown`, {
        method: "POST",
        headers: upHeaders,
        body: JSON.stringify(body),
      });
      const respHeaders = new Headers(upResp.headers);
      for (const [k, v] of Object.entries(corsHeaders())) respHeaders.set(k, v);
      respHeaders.set("x-trace-id", traceId);
      return new Response(upResp.body, { status: upResp.status, headers: respHeaders });
    }

    // Proxy documents, dataprep, traces, and typed city domain routes.
    const proxyMap: Array<[string, string, boolean]> = [
      ["/api/documents", "/v1/dataprep/documents", allowAnon],
      ["/api/dataprep/", "/v1/dataprep/", false],
      ["/api/traces", "/v1/traces", allowAnon],
      ["/api/languages", "/v1/languages", true],
      [`/api/domain/${manifest.city_id}`, `/api/domain/${manifest.city_id}`, allowAnon],
    ];

    if (url.pathname.startsWith("/api/documents/") && url.pathname.endsWith("/source")) {
      const actor = await authenticate(req, allowAnon);
      if (actor instanceof Response) return actor;
      const targetPath = url.pathname.replace(/^\/api\/documents\//, "/v1/documents/");
      const upResp = await fetcher(`${opeaUrl}${targetPath}${url.search}`, {
        method: req.method,
        headers: upstreamHeaders(req, actor, traceparent),
      });
      const respHeaders = new Headers(upResp.headers);
      for (const [k, v] of Object.entries(corsHeaders())) respHeaders.set(k, v);
      respHeaders.set("x-trace-id", traceId);
      return new Response(upResp.body, { status: upResp.status, headers: respHeaders });
    }

    for (const [prefix, targetPrefix, routeAllowsAnon] of proxyMap) {
      if (url.pathname === prefix || url.pathname.startsWith(prefix + "/") || (prefix.endsWith("/") && url.pathname.startsWith(prefix))) {
        const actor = await authenticate(req, routeAllowsAnon);
        if (actor instanceof Response) return actor;
        const suffix = url.pathname.slice(prefix.length);
        const target = `${opeaUrl}${targetPrefix}${suffix}${url.search}`;
        const hasBody = !["GET", "HEAD"].includes(req.method);
        const upResp = await fetcher(target, {
          method: req.method,
          headers: upstreamHeaders(req, actor, traceparent),
          body: hasBody ? req.body : undefined,
        });
        const respHeaders = new Headers(upResp.headers);
        for (const [k, v] of Object.entries(corsHeaders())) respHeaders.set(k, v);
        respHeaders.set("x-trace-id", traceId);
        return new Response(upResp.body, { status: upResp.status, headers: respHeaders });
      }
    }

    return jsonResponse({ detail: "NOT_FOUND" }, 404, { "x-trace-id": traceId });
  };
}

export function startBffServer(manifest: CityManifest, options: BffOptions = {}) {
  const hostname = options.hostname ?? process.env.BFF_HOST ?? "127.0.0.1";
  const port = options.port ?? Number(process.env.BFF_PORT ?? manifest.ports.bff);
  const handler = createBffHandler(manifest, options);
  return Bun.serve({
    hostname,
    port,
    fetch: handler,
  });
}
