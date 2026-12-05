// SPDX-License-Identifier: Apache-2.0
import { describe, expect, test } from "bun:test";
import { SignJWT } from "jose";
import type { CityManifest } from "./manifest.ts";
import { createBffHandler } from "./server.ts";

const staffManifest: CityManifest = {
  city_id: "alpha_staff_city",
  display_name: "Alpha Staff Municipal AI Assistant",
  subtitle: "Internal Municipal Staff Portal",
  access_mode: "staff_only",
  supported_languages: ["mk", "sq", "en"],
  default_language: "mk",
  ports: { opea: 8103, bff: 3103, frontend: 5103 },
  okf: {
    mode: "okf_only",
    default_graph: "GRAPH",
    authorized_graphs: ["OKF_alpha_v1"],
    required_chat_labels: ["review_status_approved"],
  },
  roles: [
    { id: "record_reviewer", label: "Record Reviewer", description: "Reviews records", can_write: true },
    {
      id: "record_approver",
      label: "Record Approver",
      description: "Approves registry updates",
      can_write: true,
      can_approve: true,
    },
  ],
  approver_roles: ["record_approver"],
  disclaimers: { banner: "Internal staff only." },
  feature_flags: {},
};

const publicManifest: CityManifest = {
  ...staffManifest,
  city_id: "beta_public_city",
  display_name: "Beta Public Advisory",
  access_mode: "public_with_staff_mode",
  supported_languages: ["uk", "en"],
  default_language: "uk",
  okf: { mode: "hybrid", default_graph: "GRAPH", authorized_graphs: ["OKF_beta_v1"] },
  roles: [{ id: "municipal_advisor", label: "Advisor", description: "Municipal advisor", can_write: true }],
};

describe("genie-bff contracts", () => {
  test("fails fast at startup when GENIE_AUTH_MODE is unset and enforces loopback + city_scope", async () => {
    const prev = process.env.GENIE_AUTH_MODE;
    delete process.env.GENIE_AUTH_MODE;
    try {
      expect(() => createBffHandler(staffManifest)).toThrow(/GENIE_AUTH_MODE/);
    } finally {
      if (prev !== undefined) process.env.GENIE_AUTH_MODE = prev;
    }

    const handle = createBffHandler(staffManifest, { authMode: "dev", devSecret: "unit-test-secret" });

    // Non-loopback Host/URL is rejected on /api/dev/token.
    const remoteTok = await handle(
      new Request("http://100.109.70.44:3103/api/dev/token", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ roles: ["record_approver"] }),
      }),
    );
    expect(remoteTok.status).toBe(403);

    // JWT without explicit city_scope claim is rejected with 403 CITY_SCOPE_MISMATCH.
    const noScopeJwt = await new SignJWT({ sub: "no-scope", name: "NoScope", roles: ["record_approver"] })
      .setProtectedHeader({ alg: "HS256" })
      .setIssuedAt()
      .setExpirationTime("1h")
      .sign(new TextEncoder().encode("unit-test-secret"));
    const noScopeRes = await handle(
      new Request("http://127.0.0.1:3103/api/me/context", {
        headers: { authorization: `Bearer ${noScopeJwt}` },
      }),
    );
    expect(noScopeRes.status).toBe(403);
  });

  test("staff_only city rejects anonymous chat with 401 and accepts minted dev JWT with forced review label", async () => {
    let capturedBody: Record<string, unknown> | null = null;
    let capturedTraceparent: string | null = null;
    const mockFetch = async (_url: string | URL | Request, init?: RequestInit) => {
      capturedTraceparent = new Headers(init?.headers).get("traceparent");
      capturedBody = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
      return new Response(JSON.stringify({ text: "ok", source_documents: [], metadata: { is_grounded: true } }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    };

    const handle = createBffHandler(staffManifest, { authMode: "dev", fetchImpl: mockFetch });

    const unauth = await handle(
      new Request("http://localhost/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ messages: "test" }),
      }),
    );
    expect(unauth.status).toBe(401);

    const badSubRes = await handle(
      new Request("http://localhost/api/dev/token", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ sub: 12345, roles: ["record_approver"] }),
      }),
    );
    expect(badSubRes.status).toBe(400);

    const tokenRes = await handle(
      new Request("http://localhost/api/dev/token", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ sub: "staff-1", name: "Staff Approver", roles: ["record_approver"] }),
      }),
    );
    expect(tokenRes.status).toBe(200);
    const { access_token } = (await tokenRes.json()) as { access_token: string };

    const chatRes = await handle(
      new Request("http://localhost/api/chat", {
        method: "POST",
        headers: {
          "content-type": "application/json",
          authorization: `Bearer ${access_token}`,
          traceparent: "00-11111111111111111111111111111111-2222222222222222-01",
        },
        body: JSON.stringify({ messages: "registry records near site", language: "mk" }),
      }),
    );
    expect(chatRes.status).toBe(200);
    expect(capturedTraceparent as string | null).toBe("00-11111111111111111111111111111111-2222222222222222-01");
    const ctx = (capturedBody as Record<string, unknown> | null)?.context as Record<string, unknown>;
    expect(ctx.categoryLabels).toEqual(["review_status_approved"]);
    expect(ctx.exclude_legacy).toBe(true);
    expect(ctx.authorized_graph_names).toEqual(["OKF_alpha_v1"]);
  });

  test("public_with_staff_mode city allows anonymous chat and rejects unsupported ru locale on chat and translate", async () => {
    const mockFetch = async () =>
      new Response(JSON.stringify({ text: "ok", source_documents: [], metadata: {} }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });

    const handle = createBffHandler(publicManifest, { authMode: "dev", fetchImpl: mockFetch });

    const badLang = await handle(
      new Request("http://localhost/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ messages: "municipal inquiry", language: "ru" }),
      }),
    );
    expect(badLang.status).toBe(400);

    const badSrcTranslate = await handle(
      new Request("http://localhost/api/translate/markdown", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ text: "Привет", source_language: "ru", target_language: "en" }),
      }),
    );
    expect(badSrcTranslate.status).toBe(400);

    const badTgtTranslate = await handle(
      new Request("http://localhost/api/translate/markdown", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ text: "Hello", source_language: "en", target_language: "ru" }),
      }),
    );
    expect(badTgtTranslate.status).toBe(400);

    const badJson = await handle(
      new Request("http://localhost/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: "{broken-json",
      }),
    );
    expect(badJson.status).toBe(400);

    const nullJson = await handle(
      new Request("http://localhost/api/translate/markdown", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: "null",
      }),
    );
    expect(nullJson.status).toBe(400);

    const okAnon = await handle(
      new Request("http://localhost/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ messages: "municipal building guide", language: "uk" }),
      }),
    );
    expect(okAnon.status).toBe(200);
  });
});
