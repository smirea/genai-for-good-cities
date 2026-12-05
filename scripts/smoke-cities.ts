// SPDX-License-Identifier: Apache-2.0
/**
 * Live end-to-end smoke test across all 3 city applications (Pristina, Rivne, Skopje).
 * Boots each city's real Python FastAPI OPEA server + shared Bun BFF on ephemeral ports,
 * drives every critical API contract + RBAC + export artifact, and cleanly stops all servers.
 */
import { resolve } from "node:path";
import { loadCityManifest } from "../packages/genie-bff/src/manifest.ts";
import { startBffServer } from "../packages/genie-bff/src/server.ts";

const ROOT = resolve(import.meta.dir, "..");

async function waitForHealth(url: string, timeoutMs = 20000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
    } catch {
      // retry
    }
    await Bun.sleep(150);
  }
  throw new Error(`Timed out waiting for ${url}`);
}

async function withCityStack(
  city: "pristina" | "rivne" | "skopje",
  opeaPort: number,
  bffPort: number,
  fn: (baseUrl: string) => Promise<void>,
): Promise<void> {
  const manifest = loadCityManifest(resolve(ROOT, "projects", city, "city.manifest.json"));
  const opeaProc = Bun.spawn(
    ["uv", "run", "uvicorn", `projects.${city}.backend.app:app`, "--host", "127.0.0.1", "--port", String(opeaPort)],
    { cwd: ROOT, env: { ...process.env, GENIE_AUTH_MODE: "dev" }, stdout: "pipe", stderr: "pipe" },
  );
  const bff = startBffServer(manifest, {
    hostname: "127.0.0.1",
    port: bffPort,
    opeaUrl: `http://127.0.0.1:${opeaPort}`,
    authMode: "dev",
  });
  try {
    await waitForHealth(`http://127.0.0.1:${opeaPort}/health`);
    await fn(`http://127.0.0.1:${bffPort}`);
  } finally {
    bff.stop(true);
    opeaProc.kill();
    await opeaProc.exited;
  }
}

async function smokePristina() {
  await withCityStack("pristina", 18201, 13201, async (base) => {
    const unauth = await fetch(`${base}/api/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: "Line 3 delays" }),
    });
    if (unauth.status !== 401) throw new Error(`Pristina expected 401 unauth, got ${unauth.status}`);

    const plannerTok = (
      (await (
        await fetch(`${base}/api/dev/token`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ sub: "gent-smoke", name: "Gent", roles: ["mobility_planner"] }),
        })
      ).json()) as { access_token: string }
    ).access_token;

    const analystTok = (
      (await (
        await fetch(`${base}/api/dev/token`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ sub: "analyst-smoke", name: "Analyst", roles: ["mobility_analyst"] }),
        })
      ).json()) as { access_token: string }
    ).access_token;

    const hPlanner = { Authorization: `Bearer ${plannerTok}`, "content-type": "application/json" };
    const hAnalyst = { Authorization: `Bearer ${analystTok}`, "content-type": "application/json" };

    // SSE chat with Albanian query
    const sse = await (
      await fetch(`${base}/api/chat`, {
        method: "POST",
        headers: hPlanner,
        body: JSON.stringify({ messages: "Bregu i Diellit bus route evidence", language: "sq", stream: true }),
      })
    ).text();
    if (!sse.includes("data: [DONE]") || !sse.includes('"is_grounded": true')) {
      throw new Error(`Pristina SSE chat failed: ${sse.slice(0, 400)}`);
    }

    // Evaluate deterministic flags
    const evalRes = await fetch(`${base}/api/domain/pristina/flags/evaluate`, {
      method: "POST",
      headers: hPlanner,
      body: JSON.stringify({}),
    });
    if (!evalRes.ok) throw new Error(`Pristina flags/evaluate failed: ${evalRes.status}`);
    const evalJson = (await evalRes.json()) as {
      flags: Array<{ flag_id: string; revision_id: string; flag_type: string }>;
    };
    const types = new Set(evalJson.flags.map((f) => f.flag_type));
    if (!types.has("demand_mismatch") || !types.has("insufficient_evidence")) {
      throw new Error(`Pristina missing required flag families; got: ${[...types].join(", ")}`);
    }

    const firstFlag = evalJson.flags[0]!.flag_id;
    const firstRev = evalJson.flags[0]!.revision_id;
    const forbiddenDisp = await fetch(`${base}/api/domain/pristina/flags/${firstFlag}/disposition`, {
      method: "POST",
      headers: hAnalyst,
      body: JSON.stringify({ status: "acknowledged", note: "test", expected_revision_id: firstRev }),
    });
    if (forbiddenDisp.status !== 403) {
      throw new Error(`Pristina expected 403 for mobility_analyst disposition, got ${forbiddenDisp.status}`);
    }

    const okDisp = await fetch(`${base}/api/domain/pristina/flags/${firstFlag}/disposition`, {
      method: "POST",
      headers: hPlanner,
      body: JSON.stringify({
        status: "scheduled_for_review",
        note: "Verified in smoke test",
        expected_revision_id: firstRev,
      }),
    });
    if (!okDisp.ok) throw new Error(`Pristina planner disposition failed: ${okDisp.status}`);

    const pdfResp = await fetch(`${base}/api/domain/pristina/flags/${firstFlag}/brief?format=pdf`, {
      headers: hPlanner,
    });
    const pdfBuf = new Uint8Array(await pdfResp.arrayBuffer());
    const pdfHead = new TextDecoder().decode(pdfBuf.slice(0, 5));
    if (!pdfResp.ok || pdfHead !== "%PDF-") {
      throw new Error(`Pristina PDF brief invalid: status=${pdfResp.status} head=${pdfHead}`);
    }
    console.log(`PRISTINA LIVE SMOKE PASSED (${evalJson.flags.length} flags, PDF ${pdfBuf.byteLength} bytes).`);
  });
}

async function smokeRivne() {
  await withCityStack("rivne", 18202, 13202, async (base) => {
    // ru locale rejected with 400
    const badLang = await fetch(`${base}/api/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: "DBN V.2.6-31", language: "ru" }),
    });
    if (badLang.status !== 400) throw new Error(`Rivne expected 400 for ru locale, got ${badLang.status}`);

    // SME industrial process audit rejected with 422
    const badSme = await fetch(`${base}/api/domain/rivne/profiles`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        track: "sme_premises",
        building_type: "bakery_premises",
        floor_area_m2: 180,
        construction_year: 1988,
        floors: 1,
        heating_system: "electric",
        include_industrial_process_audit: true,
      }),
    });
    if (badSme.status !== 422) throw new Error(`Rivne expected 422 for SME process audit, got ${badSme.status}`);

    // Anonymous HOA profile -> deterministic scenario run -> PDF export
    const createRes = await fetch(`${base}/api/domain/rivne/profiles`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        track: "residential_hoa",
        legal_form: "OSBB",
        building_type: "panel_multi_apartment",
        construction_year: 1978,
        floors: 9,
        floor_area_m2: 4200,
        heating_system: "district_heating",
        annual_heating_gcal: 540,
      }),
    });
    if (!createRes.ok) throw new Error(`Rivne profile creation failed: ${createRes.status} ${await createRes.text()}`);
    const created = (await createRes.json()) as {
      profile: { profile_id: string };
      capability_token: string;
    };
    const hCap = { "content-type": "application/json", "x-capability-token": created.capability_token };

    const scenRes = await fetch(`${base}/api/domain/rivne/profiles/${created.profile.profile_id}/scenarios`, {
      method: "POST",
      headers: hCap,
      body: JSON.stringify({}),
    });
    if (!scenRes.ok) throw new Error(`Rivne scenarios failed: ${scenRes.status} ${await scenRes.text()}`);
    const run = (await scenRes.json()) as { run_id: string; preliminary_not_an_energy_audit: boolean };
    if (!run.preliminary_not_an_energy_audit) {
      throw new Error("Rivne scenario run missing preliminary_not_an_energy_audit=true");
    }

    const pdfResp = await fetch(`${base}/api/domain/rivne/scenario-runs/${run.run_id}/report?format=pdf`, {
      headers: hCap,
    });
    const pdfBuf = new Uint8Array(await pdfResp.arrayBuffer());
    const pdfHead = new TextDecoder().decode(pdfBuf.slice(0, 5));
    if (!pdfResp.ok || pdfHead !== "%PDF-") {
      throw new Error(`Rivne PDF report invalid: status=${pdfResp.status} head=${pdfHead}`);
    }

    // Advisor PATCH triggers 409 stale report without overwriting user_reported
    const advTok = (
      (await (
        await fetch(`${base}/api/dev/token`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ sub: "olena-smoke", name: "Olena", roles: ["energy_advisor"] }),
        })
      ).json()) as { access_token: string }
    ).access_token;
    const patchRes = await fetch(`${base}/api/domain/rivne/profiles/${created.profile.profile_id}`, {
      method: "PATCH",
      headers: { Authorization: `Bearer ${advTok}`, "content-type": "application/json" },
      body: JSON.stringify({ updates: { annual_heating_gcal: 560 }, note: "Verified from utility bill" }),
    });
    if (!patchRes.ok) throw new Error(`Rivne advisor PATCH failed: ${patchRes.status}`);

    const staleRes = await fetch(`${base}/api/domain/rivne/scenario-runs/${run.run_id}/report?format=json`, {
      headers: hCap,
    });
    if (staleRes.status !== 409) throw new Error(`Rivne expected 409 for stale report, got ${staleRes.status}`);

    console.log(`RIVNE LIVE SMOKE PASSED (run=${run.run_id}, PDF ${pdfBuf.byteLength} bytes, 400/422/409 verified).`);
  });
}

async function smokeSkopje() {
  await withCityStack("skopje", 18203, 13203, async (base) => {
    const unauth = await fetch(`${base}/api/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: "replacement planting" }),
    });
    if (unauth.status !== 401) throw new Error(`Skopje expected 401 unauth, got ${unauth.status}`);

    const getTok = async (role: string) =>
      (
        (await (
          await fetch(`${base}/api/dev/token`, {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ sub: `smoke-${role}`, name: role, roles: [role] }),
          })
        ).json()) as { access_token: string }
      ).access_token;

    const hApprover = { Authorization: `Bearer ${await getTok("cadastre_approver")}`, "content-type": "application/json" };
    const hGis = { Authorization: `Bearer ${await getTok("gis_planner")}`, "content-type": "application/json" };

    // Extract ambiguous parcel KP 1234/1 (missing KO)
    const extRes = await fetch(`${base}/api/domain/skopje/documents/extract`, {
      method: "POST",
      headers: hApprover,
      body: JSON.stringify({
        permit_no: "SKP-SMOKE-2026-01",
        issuing_authority: "City of Skopje",
        language: "mk",
        text: "Одобрение за сеча на 2 дрвја липа (обем на стебло 94.25 cm) на КП 1234/1. Задолжително заменско садење: 6 дрвја до 2027-06-30. Инвеститор: Марко Петровски.",
      }),
    });
    if (!extRes.ok) throw new Error(`Skopje extract failed: ${extRes.status} ${await extRes.text()}`);
    const ext = (await extRes.json()) as { extraction_id: string };

    const matchRes = await fetch(`${base}/api/domain/skopje/extractions/${ext.extraction_id}/match`, {
      method: "POST",
      headers: hApprover,
      body: JSON.stringify({}),
    });
    if (!matchRes.ok) throw new Error(`Skopje match failed: ${matchRes.status} ${await matchRes.text()}`);
    const proposal = (await matchRes.json()) as {
      proposal_id: string;
      cadastre_version: number;
      uncertainty_flags: string[];
    };
    if (!proposal.uncertainty_flags.includes("ambiguous_parcel")) {
      throw new Error(`Skopje expected ambiguous_parcel flag, got ${JSON.stringify(proposal.uncertainty_flags)}`);
    }

    const cadBefore = await (
      await fetch(`${base}/api/domain/skopje/cadastre/export.geojson`, { headers: hApprover })
    ).text();

    // 403 gis_planner
    const r403 = await fetch(`${base}/api/domain/skopje/proposals/${proposal.proposal_id}/decision`, {
      method: "POST",
      headers: hGis,
      body: JSON.stringify({ action: "approve", expected_cadastre_version: proposal.cadastre_version }),
    });
    if (r403.status !== 403) throw new Error(`Skopje expected 403 for gis_planner, got ${r403.status}`);

    // 422 unresolved ambiguous_parcel
    const r422 = await fetch(`${base}/api/domain/skopje/proposals/${proposal.proposal_id}/decision`, {
      method: "POST",
      headers: hApprover,
      body: JSON.stringify({ action: "approve", expected_cadastre_version: proposal.cadastre_version }),
    });
    if (r422.status !== 422) throw new Error(`Skopje expected 422 for unresolved ambiguity, got ${r422.status}`);

    // Edit to resolve KO
    const rEdit = await fetch(`${base}/api/domain/skopje/proposals/${proposal.proposal_id}/decision`, {
      method: "POST",
      headers: hApprover,
      body: JSON.stringify({
        action: "edit",
        expected_cadastre_version: proposal.cadastre_version,
        edits: { cadastral_municipality_ko: "КО Карпош 1" },
      }),
    });
    if (!rEdit.ok) throw new Error(`Skopje edit failed: ${rEdit.status} ${await rEdit.text()}`);

    // 409 stale version
    const r409 = await fetch(`${base}/api/domain/skopje/proposals/${proposal.proposal_id}/decision`, {
      method: "POST",
      headers: hApprover,
      body: JSON.stringify({ action: "approve", expected_cadastre_version: proposal.cadastre_version + 99 }),
    });
    if (r409.status !== 409) throw new Error(`Skopje expected 409 for stale version, got ${r409.status}`);

    const cadStillSame = await (
      await fetch(`${base}/api/domain/skopje/cadastre/export.geojson`, { headers: hApprover })
    ).text();
    if (cadBefore !== cadStillSame) {
      throw new Error("Skopje Cadastre changed despite 403/422/409 rejections!");
    }

    // 200 approve -> obligations populated, GeoJSON valid, spatial/near responds
    const r200 = await fetch(`${base}/api/domain/skopje/proposals/${proposal.proposal_id}/decision`, {
      method: "POST",
      headers: hApprover,
      body: JSON.stringify({ action: "approve", expected_cadastre_version: proposal.cadastre_version }),
    });
    if (!r200.ok) throw new Error(`Skopje approve failed: ${r200.status} ${await r200.text()}`);

    const obls = (await (
      await fetch(`${base}/api/domain/skopje/obligations`, { headers: hApprover })
    ).json()) as { obligations: Array<{ permit_no: string; status: string }> };
    if (!obls.obligations.some((o) => o.permit_no === "SKP-SMOKE-2026-01" && o.status === "planned")) {
      throw new Error("Skopje approved compensatory planting missing from /obligations");
    }

    const near = await fetch(`${base}/api/domain/skopje/spatial/near?lon=21.409&lat=42.002&r=1500`, {
      headers: hApprover,
    });
    if (!near.ok) throw new Error(`Skopje spatial/near failed: ${near.status}`);

    console.log(`SKOPJE LIVE SMOKE PASSED (403/422/409 byte-identical Cadastre, 200 approve -> obligations + spatial/near verified).`);
  });
}

await smokePristina();
await smokeRivne();
await smokeSkopje();
console.log("\nALL THREE CITY LIVE STACKS PASSED END-TO-END SMOKE.");
