# SPDX-License-Identifier: Apache-2.0
"""Rivne Energy Advisory AI Assistant FastAPI app mounted on GENIE.AI + OPEA overlay."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from genie_overlay.app import create_genie_app
from genie_overlay.auth import AuthenticatedActor, KeycloakTokenValidator
from genie_overlay.protocol import RequestContext, RetrievedChunk, SourceDocument
from genie_overlay.store import SQLiteHybridStore, build_knowledge_store

from projects.rivne.backend.domain import (
    CTP_SCOPE_NOTICE,
    CTP_SCOPE_NOTICE_UK,
    ZHBK_SCOPE_NOTICE,
    ZHBK_SCOPE_NOTICE_UK,
    FreeTextIntakeRequest,
    ProfileCreateRequest,
    ProfilePatchRequest,
    ScenarioRunRequest,
    apply_profile_updates,
    build_catalogue,
    build_initial_profile_fields,
    build_report_payload,
    build_rivne_glossary,
    compute_completeness,
    enforce_numeric_traceability,
    parse_guided_intake_text,
    render_report_markdown,
    render_report_pdf,
    run_deterministic_scenarios,
    summarize_provenance,
    validate_no_street_pii,
    validate_sme_scope,
)
from projects.rivne.backend.seed import SYNTHETIC_DEMO_ADVISOR_PROFILES, seed_rivne_corpus

ADVISOR_ROLES = {"energy_advisor", "municipal_energy_manager"}

RIVNE_SYSTEM_PROMPT = (
    "You are the Rivne Energy Advisory AI Assistant (Rivne Energy Efficiency Office & Office for Decarbonisation), "
    "built on the GENIE.AI framework. Answer ONLY from the retrieved municipal and Ukrainian regulatory evidence. "
    "Never invent costs, savings, payback years, or reimbursement caps. Always label estimates as preliminary and "
    "not a substitute for a certified energy audit using DSTU 9190:2022 methodology. Never propose modifying municipal ЦТП (CTP); "
    "only discuss building-owned ІТП (ITP). Never recommend or rank commercial banks, suppliers, or contractors."
)

RIVNE_ABSTENTION_MESSAGE = (
    "Insufficient verified evidence in the approved Rivne Energy Efficiency Office knowledge base to answer this "
    "question. For building-specific estimates, complete a Guided Building Profile or consult an advisor at the "
    "Rivne Energy Efficiency Office."
)

RIVNE_ABSTENTION_MESSAGE_UK = (
    "У затвердженій базі знань Офісу з енергоефективності Рівного недостатньо перевірених джерел для відповіді на "
    "це запитання. Для оцінок щодо конкретного будинку заповніть профіль будівлі або зверніться до радника Офісу з "
    "енергоефективності Рівного."
)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class RivneDomainStore:
    """SQLite persistence for Rivne building profiles (capability-token protected) and immutable scenario runs."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._lock = threading.RLock()
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS rivne_profiles (
                    profile_id TEXT PRIMARY KEY,
                    capability_token_hash TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    track TEXT NOT NULL,
                    label TEXT,
                    is_synthetic_demo INTEGER NOT NULL DEFAULT 0,
                    fields_json TEXT NOT NULL,
                    comfort_concerns_json TEXT NOT NULL,
                    advisor_notes_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rivne_scenario_runs (
                    run_id TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    profile_version INTEGER NOT NULL,
                    inputs_hash TEXT NOT NULL,
                    catalogue_version TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_rivne_runs_profile ON rivne_scenario_runs(profile_id);
                """
            )
            self._conn.commit()

    def _row_to_profile(self, row: sqlite3.Row) -> dict[str, Any]:
        fields = json.loads(row["fields_json"])
        comfort = json.loads(row["comfort_concerns_json"])
        advisor_notes = json.loads(row["advisor_notes_json"])
        track = row["track"]
        completeness, missing = compute_completeness(track, fields)

        scope_notices: list[str] = []
        scope_notices_uk: list[str] = []
        if (fields.get("connected_to_municipal_ctp") or {}).get("value") or (
            fields.get("heating_system") or {}
        ).get("value") == "district_heating":
            scope_notices.append(CTP_SCOPE_NOTICE)
            scope_notices_uk.append(CTP_SCOPE_NOTICE_UK)
        if (fields.get("legal_form") or {}).get("value") == "ZhBK":
            scope_notices.append(ZHBK_SCOPE_NOTICE)
            scope_notices_uk.append(ZHBK_SCOPE_NOTICE_UK)

        return {
            "profile_id": row["profile_id"],
            "version": int(row["version"]),
            "track": track,
            "label": row["label"],
            "is_synthetic_demo": bool(row["is_synthetic_demo"]),
            "completeness_score": completeness,
            "missing_fields": missing,
            "comfort_concerns": comfort,
            "fields": fields,
            "provenance_summary": summarize_provenance(fields),
            "advisor_notes": advisor_notes,
            "scope_notices": scope_notices,
            "scope_notices_uk": scope_notices_uk,
            "privacy_notice": (
                "Street address is optional and excluded from reports and aggregates. No public or citywide "
                "location-linked outage or generator map is ever stored or exposed."
            ),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def create_profile(
        self,
        *,
        profile_id: str,
        raw_token: str,
        track: str,
        fields: dict[str, dict[str, Any]],
        comfort_concerns: list[str],
        label: str | None = None,
        is_synthetic_demo: bool = False,
        now_iso: str,
    ) -> dict[str, Any]:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute(
                """
                INSERT INTO rivne_profiles (
                    profile_id, capability_token_hash, version, track, label, is_synthetic_demo,
                    fields_json, comfort_concerns_json, advisor_notes_json, created_at, updated_at
                ) VALUES (?, ?, 1, ?, ?, ?, ?, ?, '[]', ?, ?)
                """,
                (
                    profile_id,
                    _hash_token(raw_token),
                    track,
                    label,
                    1 if is_synthetic_demo else 0,
                    json.dumps(fields, ensure_ascii=False),
                    json.dumps(comfort_concerns, ensure_ascii=False),
                    now_iso,
                    now_iso,
                ),
            )
            self._conn.commit()
            return self.get_profile(profile_id)  # type: ignore[return-value]

    def get_profile_row(self, profile_id: str) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute(
                "SELECT * FROM rivne_profiles WHERE profile_id = ?",
                (profile_id,),
            ).fetchone()

    def get_profile(self, profile_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.get_profile_row(profile_id)
            if not row:
                return None
            return self._row_to_profile(row)

    def verify_capability_token(self, profile_id: str, raw_token: str | None) -> bool:
        if not raw_token:
            return False
        row = self.get_profile_row(profile_id)
        if not row:
            return False
        return hmac.compare_digest(row["capability_token_hash"], _hash_token(raw_token.strip()))

    def update_profile(
        self,
        profile_id: str,
        *,
        fields: dict[str, dict[str, Any]],
        comfort_concerns: list[str],
        advisor_notes: list[dict[str, Any]],
        now_iso: str,
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            cur = self._conn.cursor()
            if expected_version is not None:
                cur.execute(
                    """
                    UPDATE rivne_profiles
                    SET version = version + 1,
                        fields_json = ?,
                        comfort_concerns_json = ?,
                        advisor_notes_json = ?,
                        updated_at = ?
                    WHERE profile_id = ? AND version = ?
                    """,
                    (
                        json.dumps(fields, ensure_ascii=False),
                        json.dumps(comfort_concerns, ensure_ascii=False),
                        json.dumps(advisor_notes, ensure_ascii=False),
                        now_iso,
                        profile_id,
                        expected_version,
                    ),
                )
                if cur.rowcount == 0:
                    self._conn.rollback()
                    raise RuntimeError("VERSION_CONFLICT")
            else:
                cur.execute(
                    """
                    UPDATE rivne_profiles
                    SET version = version + 1,
                        fields_json = ?,
                        comfort_concerns_json = ?,
                        advisor_notes_json = ?,
                        updated_at = ?
                    WHERE profile_id = ?
                    """,
                    (
                        json.dumps(fields, ensure_ascii=False),
                        json.dumps(comfort_concerns, ensure_ascii=False),
                        json.dumps(advisor_notes, ensure_ascii=False),
                        now_iso,
                        profile_id,
                    ),
                )
            self._conn.commit()
            return self.get_profile(profile_id)  # type: ignore[return-value]

    def list_advisor_profiles(self) -> list[dict[str, Any]]:
        """Advisor-only directory; strips optional_address and capability tokens."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM rivne_profiles ORDER BY updated_at DESC LIMIT 50"
            ).fetchall()
            out: list[dict[str, Any]] = []
            for row in rows:
                prof = self._row_to_profile(row)
                sanitized_fields = {k: v for k, v in prof["fields"].items() if k != "optional_address"}
                out.append(
                    {
                        "profile_id": prof["profile_id"],
                        "label": prof["label"],
                        "is_synthetic_demo": prof["is_synthetic_demo"],
                        "track": prof["track"],
                        "version": prof["version"],
                        "completeness_score": prof["completeness_score"],
                        "missing_fields": prof["missing_fields"],
                        "legal_form": (sanitized_fields.get("legal_form") or {}).get("value"),
                        "building_type": (sanitized_fields.get("building_type") or {}).get("value"),
                        "district": (sanitized_fields.get("district") or {}).get("value"),
                        "updated_at": prof["updated_at"],
                    }
                )
            return out

    @staticmethod
    def _sanitize_run_snapshot(run_payload: dict[str, Any]) -> dict[str, Any]:
        snap = run_payload.get("profile_snapshot")
        if isinstance(snap, dict) and isinstance(snap.get("fields"), dict) and "optional_address" in snap["fields"]:
            clean_fields = {k: v for k, v in snap["fields"].items() if k != "optional_address"}
            return {**run_payload, "profile_snapshot": {**snap, "fields": clean_fields}}
        return run_payload

    def save_scenario_run(self, run_payload: dict[str, Any], *, now_iso: str) -> dict[str, Any]:
        with self._lock:
            run_id = f"run-{secrets.token_hex(6)}"
            sanitized = self._sanitize_run_snapshot(run_payload)
            stored = {"run_id": run_id, **sanitized, "created_at": now_iso}
            cur = self._conn.cursor()
            cur.execute(
                """
                INSERT INTO rivne_scenario_runs (
                    run_id, profile_id, profile_version, inputs_hash, catalogue_version, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    stored["profile_id"],
                    int(stored["profile_version"]),
                    stored["inputs_hash"],
                    stored["catalogue_version"],
                    json.dumps(stored, ensure_ascii=False),
                    now_iso,
                ),
            )
            self._conn.commit()
            return stored

    def get_scenario_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM rivne_scenario_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if not row:
                return None
            return self._sanitize_run_snapshot(json.loads(row["payload_json"]))

    def list_runs_for_profile(self, profile_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload_json FROM rivne_scenario_runs WHERE profile_id = ? ORDER BY created_at DESC",
                (profile_id,),
            ).fetchall()
            return [self._sanitize_run_snapshot(json.loads(r["payload_json"])) for r in rows]

    def list_recent_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload_json FROM rivne_scenario_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [self._sanitize_run_snapshot(json.loads(r["payload_json"])) for r in rows]

    def seed_demo_profiles(self) -> None:
        now_iso = datetime.now(UTC).isoformat()
        for item in SYNTHETIC_DEMO_ADVISOR_PROFILES:
            pid = item["profile_id"]
            if self.get_profile_row(pid) is not None:
                continue
            req = ProfileCreateRequest(**item["payload"])
            fields = build_initial_profile_fields(
                req,
                allow_verified_municipal=False,
                actor_name="Synthetic Seeder",
                now_iso=now_iso,
            )
            self.create_profile(
                profile_id=pid,
                raw_token=secrets.token_urlsafe(32),
                track=req.track,
                fields=fields,
                comfort_concerns=req.comfort_concerns,
                label=item["label"],
                is_synthetic_demo=True,
                now_iso=now_iso,
            )


def build_app(
    db_path: str | Path = ":memory:",
    *,
    auth_mode: str | None = None,
) -> FastAPI:
    store = build_knowledge_store(db_path=db_path, graph_name="OKF_rivne_v1")
    if isinstance(store, SQLiteHybridStore):
        seed_rivne_corpus(store)
        domain_conn = store._conn
    else:
        domain_conn = sqlite3.connect(str(db_path), check_same_thread=False)
        domain_conn.row_factory = sqlite3.Row
    domain_store = RivneDomainStore(domain_conn)
    domain_store.seed_demo_profiles()
    validator = KeycloakTokenValidator(auth_mode=auth_mode, city_id="rivne")

    def _try_advisor(request: Request) -> AuthenticatedActor | None:
        if not request.headers.get("authorization"):
            return None
        actor = validator.authenticate_request(request, allow_anonymous=False)
        if actor.city_scope != "rivne":
            raise HTTPException(status_code=403, detail="CITY_SCOPE_MISMATCH")
        if actor.roles & ADVISOR_ROLES:
            return actor
        raise HTTPException(
            status_code=403,
            detail=f"FORBIDDEN: requires one of {sorted(ADVISOR_ROLES)}",
        )

    def _authorize_profile_access(profile_id: str, request: Request) -> tuple[bool, AuthenticatedActor | None]:
        """Returns (is_advisor, actor). Requires valid X-Capability-Token OR advisor JWT."""
        advisor = _try_advisor(request)
        if advisor is not None:
            return True, advisor
        cap = request.headers.get("x-capability-token")
        if domain_store.verify_capability_token(profile_id, cap):
            return False, None
        if domain_store.get_profile_row(profile_id) is None:
            raise HTTPException(status_code=404, detail="PROFILE_NOT_FOUND")
        raise HTTPException(
            status_code=401,
            detail="CAPABILITY_TOKEN_OR_ADVISOR_AUTH_REQUIRED",
        )

    router = APIRouter(tags=["rivne-energy-advisory"])

    @router.get("/catalogue")
    def get_catalogue(as_of: str | None = Query(default=None, description="YYYY-MM-DD valuation date")) -> dict[str, Any]:
        try:
            return build_catalogue(as_of=as_of)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/profiles/parse-intake")
    def parse_intake(req: FreeTextIntakeRequest) -> dict[str, Any]:
        """Deterministic Ukrainian/English free-text guided intake parser (zero LLM, zero storage)."""
        return parse_guided_intake_text(req.text)

    @router.post("/profiles")
    def create_profile(req: ProfileCreateRequest, request: Request) -> dict[str, Any]:
        try:
            validate_sme_scope(req.track, req.include_industrial_process_audit, req.process_audit_notes)
            validate_no_street_pii("district", req.district)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        advisor = _try_advisor(request)
        now_iso = datetime.now(UTC).isoformat()
        fields = build_initial_profile_fields(
            req,
            allow_verified_municipal=advisor is not None,
            actor_name=advisor.name if advisor else "Public User",
            now_iso=now_iso,
        )
        profile_id = f"prof-{secrets.token_hex(6)}"
        raw_token = secrets.token_urlsafe(32)
        profile = domain_store.create_profile(
            profile_id=profile_id,
            raw_token=raw_token,
            track=req.track,
            fields=fields,
            comfort_concerns=req.comfort_concerns,
            now_iso=now_iso,
        )
        return {
            "profile": profile,
            "capability_token": raw_token,
        }

    @router.get("/profiles/{profile_id}")
    def get_profile(profile_id: str, request: Request) -> dict[str, Any]:
        is_advisor, _ = _authorize_profile_access(profile_id, request)
        profile = domain_store.get_profile(profile_id)
        if not profile:
            raise HTTPException(status_code=404, detail="PROFILE_NOT_FOUND")
        if is_advisor and "optional_address" in (profile.get("fields") or {}):
            redacted_fields = {k: v for k, v in profile["fields"].items() if k != "optional_address"}
            return {**profile, "fields": redacted_fields}
        return profile

    @router.patch("/profiles/{profile_id}")
    def patch_profile(profile_id: str, req: ProfilePatchRequest, request: Request) -> dict[str, Any]:
        is_advisor, advisor = _authorize_profile_access(profile_id, request)
        profile = domain_store.get_profile(profile_id)
        if not profile:
            raise HTTPException(status_code=404, detail="PROFILE_NOT_FOUND")

        try:
            validate_sme_scope(
                profile["track"],
                req.include_industrial_process_audit or bool(req.updates.get("include_industrial_process_audit")),
                req.process_audit_notes or str(req.updates.get("process_audit_notes") or ""),
            )
            validate_no_street_pii("district", req.updates.get("district"))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        now_iso = datetime.now(UTC).isoformat()
        actor_name = advisor.name if advisor else "Public Owner"
        try:
            updated_fields = apply_profile_updates(
                profile["fields"],
                req.updates,
                is_advisor=is_advisor,
                note=req.note,
                actor_name=actor_name,
                now_iso=now_iso,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        comfort = req.comfort_concerns if req.comfort_concerns is not None else profile["comfort_concerns"]
        advisor_notes = list(profile["advisor_notes"])
        if is_advisor and (req.updates or req.note):
            advisor_notes.append(
                {
                    "actor_sub": advisor.sub if advisor else "advisor",
                    "actor_name": actor_name,
                    "fields_updated": sorted(req.updates.keys()),
                    "note": req.note or "Advisor field verification",
                    "timestamp": now_iso,
                    "resulting_version": profile["version"] + 1,
                }
            )
        try:
            updated_profile = domain_store.update_profile(
                profile_id,
                fields=updated_fields,
                comfort_concerns=comfort,
                advisor_notes=advisor_notes,
                now_iso=now_iso,
                expected_version=req.expected_version,
            )
            if is_advisor and "optional_address" in (updated_profile.get("fields") or {}):
                redacted_fields = {k: v for k, v in updated_profile["fields"].items() if k != "optional_address"}
                return {**updated_profile, "fields": redacted_fields}
            return updated_profile
        except RuntimeError as exc:
            fresh = domain_store.get_profile(profile_id)
            live_ver = fresh["version"] if fresh else profile["version"]
            raise HTTPException(
                status_code=409,
                detail=f"VERSION_CONFLICT: Profile '{profile_id}' is at v{live_ver}, not v{req.expected_version}.",
            ) from exc

    @router.post("/profiles/{profile_id}/scenarios")
    def create_scenario_run(
        profile_id: str,
        request: Request,
        req: ScenarioRunRequest | None = None,
    ) -> dict[str, Any]:
        _authorize_profile_access(profile_id, request)
        profile = domain_store.get_profile(profile_id)
        if not profile:
            raise HTTPException(status_code=404, detail="PROFILE_NOT_FOUND")
        body = req or ScenarioRunRequest()
        try:
            computed = run_deterministic_scenarios(
                profile,
                as_of=body.as_of,
                include_grant_cofinancing=body.include_grant_cofinancing,
                grant_share_override=body.grant_share_override,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        now_iso = datetime.now(UTC).isoformat()
        return domain_store.save_scenario_run(computed, now_iso=now_iso)

    @router.get("/profiles/{profile_id}/scenario-runs")
    def list_profile_runs(profile_id: str, request: Request) -> dict[str, Any]:
        _authorize_profile_access(profile_id, request)
        return {"runs": domain_store.list_runs_for_profile(profile_id)}

    @router.get("/scenario-runs/{run_id}/report")
    def get_scenario_report(
        run_id: str,
        request: Request,
        format: str = Query(default="json", pattern="^(pdf|md|json)$"),
        allow_stale: bool = Query(default=False),
        lang: str = Query(default="uk"),
    ) -> Response:
        if lang not in {"uk", "en"}:
            raise HTTPException(status_code=400, detail=f"UNSUPPORTED_LANGUAGE: '{lang}'. Supported: uk, en")
        run = domain_store.get_scenario_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="SCENARIO_RUN_NOT_FOUND")

        _authorize_profile_access(run["profile_id"], request)
        profile = domain_store.get_profile(run["profile_id"])
        if not profile:
            raise HTTPException(status_code=404, detail="PROFILE_NOT_FOUND")

        try:
            report = build_report_payload(run, profile["version"], allow_stale=allow_stale)
        except PermissionError as exc:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"STALE_SCENARIO_RUN: Profile '{run['profile_id']}' was updated to v{profile['version']} "
                    f"after scenario run '{run_id}' (v{run['profile_version']}). Re-run scenarios or pass "
                    "?allow_stale=true to export with a STALE banner."
                ),
            ) from exc

        if format == "json":
            return JSONResponse(content=report)
        if format == "md":
            md = render_report_markdown(report)
            return Response(
                content=md.encode("utf-8"),
                media_type="text/markdown; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="rivne-report-{run_id}.md"'},
            )
        pdf_bytes = render_report_pdf(report, lang=lang)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="rivne-report-{run_id}.pdf"'},
        )

    @router.get("/advisor/profiles")
    def list_advisor_profiles(request: Request) -> dict[str, Any]:
        actor = validator.authenticate_request(request, allow_anonymous=False)
        validator.require_roles(actor, ADVISOR_ROLES)
        return {"profiles": domain_store.list_advisor_profiles()}

    def _authorized_scoped_runs(
        ctx: RequestContext | None,
        request_headers: dict[str, str],
    ) -> list[dict[str, Any]]:
        target_pid = ctx.profile_id if ctx and ctx.profile_id else None
        if not target_pid:
            return []
        cap_tok = request_headers.get("x-capability-token")
        auth_hdr = request_headers.get("authorization")
        authorized = domain_store.verify_capability_token(target_pid, cap_tok)
        if not authorized and auth_hdr:
            try:
                actor = validator.validate_bearer(auth_hdr)
                authorized = bool(actor.roles & ADVISOR_ROLES) and actor.city_scope == "rivne"
            except HTTPException:
                authorized = False
        if not authorized:
            return []
        return domain_store.list_runs_for_profile(target_pid)[:5]

    def _render_scenario_run_summary(latest: dict[str, Any]) -> str:
        base = latest.get("baseline_summary") or {}
        lines = [
            f"Authorized building profile {latest['profile_id']} (v{latest['profile_version']}, run {latest['run_id']}, "
            f"catalogue {latest['catalogue_version']}, preliminary not an energy audit): "
            f"floor area {base.get('floor_area_m2')} m2, baseline heating {base.get('annual_heating_kwh')} kWh/yr "
            f"({base.get('annual_heating_gcal')} Gcal/yr, {base.get('specific_heat_intensity_kwh_m2_yr')} kWh/m2*yr)."
        ]
        for sc in latest.get("scenarios") or []:
            lines.append(
                f"{sc['title_en']}: CapEx {sc['capex_uah']['mid']} UAH (net after {int(round(sc['indicative_grant_share'] * 100))}% grant "
                f"{sc['net_capex_after_grant_uah']['mid']} UAH), savings {sc['annual_energy_savings_kwh']['mid']} kWh/yr, "
                f"owner payback {sc['owner_payback_after_grant_years']['display_mid']}, "
                f"municipal fiscal payback {sc['municipal_fiscal_payback_years']['display_mid']}."
            )
        return " ".join(lines)

    def profile_scenario_chunks_provider(
        _query: str,
        ctx: RequestContext | None,
        request_headers: dict[str, str],
    ) -> list[RetrievedChunk]:
        """Supply authorized, redacted, version-bound scenario facts as cited evidence for profile-scoped chat."""
        scoped_runs = _authorized_scoped_runs(ctx, request_headers)
        if not scoped_runs:
            return []
        latest = scoped_runs[0]
        summary_text = _render_scenario_run_summary(latest)
        return [
            RetrievedChunk(
                chunk_id=f"profile-run-{latest['run_id']}",
                document_id=f"profile-run:{latest['run_id']}",
                document_name=f"Authorized Scenario Run {latest['run_id']} (Profile {latest['profile_id']} v{latest['profile_version']})",
                url=f"/api/domain/rivne/scenario-runs/{latest['run_id']}/report?format=json",
                text=summary_text,
                original_text=summary_text,
                original_language="en",
                locator=f"profile:{latest['profile_id']}:v{latest['profile_version']}",
                graph_name="OKF_rivne_v1",
                categoryLabels=["authorized_profile_scenario"],
                serviceLabels=[],
                dense_score=0.85,
                lexical_score=0.85,
                score=0.88,
                metadata={"profile_id": latest["profile_id"], "profile_version": latest["profile_version"]},
            )
        ]

    def resolve_profile_run_source(
        document_id: str,
        locator: str | None,
        request_headers: dict[str, str],
    ) -> dict[str, Any] | None:
        if not document_id.startswith("profile-run:"):
            return None
        run_id = document_id.split(":", 1)[1]
        run = domain_store.get_scenario_run(run_id)
        if not run:
            return None
        target_pid = str(run["profile_id"])
        cap_tok = request_headers.get("x-capability-token")
        auth_hdr = request_headers.get("authorization")
        authorized = domain_store.verify_capability_token(target_pid, cap_tok)
        if not authorized and auth_hdr:
            try:
                actor = validator.validate_bearer(auth_hdr)
                authorized = bool(actor.roles & ADVISOR_ROLES) and actor.city_scope == "rivne"
            except HTTPException:
                authorized = False
        if not authorized:
            return None
        summary_text = _render_scenario_run_summary(run)
        chunk_locator = locator or f"profile:{target_pid}:v{run['profile_version']}"
        return {
            "document_id": document_id,
            "document_name": f"Authorized Scenario Run {run['run_id']} (Profile {target_pid} v{run['profile_version']})",
            "graph_name": "OKF_rivne_v1",
            "original_language": "en",
            "chunks": [
                {
                    "chunk_id": f"profile-run-{run['run_id']}",
                    "document_id": document_id,
                    "document_name": f"Authorized Scenario Run {run['run_id']} (Profile {target_pid} v{run['profile_version']})",
                    "locator": chunk_locator,
                    "text": summary_text,
                    "original_text": summary_text,
                    "original_language": "en",
                    "graph_name": "OKF_rivne_v1",
                    "categoryLabels": ["authorized_profile_scenario"],
                    "serviceLabels": [],
                    "metadata": {"profile_id": target_pid, "profile_version": run["profile_version"]},
                }
            ],
        }

    def numeric_traceability_context_processor(
        answer_text: str,
        source_docs: list[SourceDocument],
        ctx: RequestContext | None,
        request_headers: dict[str, str],
    ) -> str:
        source_texts: list[str] = []
        for doc in source_docs:
            for chunk in store.get_document_chunks(doc.document_id):
                source_texts.append(chunk["text"])
                source_texts.append(chunk["original_text"])

        scoped_runs = _authorized_scoped_runs(ctx, request_headers)
        return enforce_numeric_traceability(
            answer_text,
            source_texts=source_texts,
            catalogue=build_catalogue(),
            scenario_runs=scoped_runs,
        )

    def post_translate_numeric_processor(
        answer_text: str,
        _lang: str,
        source_docs: list[SourceDocument],
        ctx: RequestContext | None,
        request_headers: dict[str, str],
    ) -> str:
        if "[Numeric traceability check:" in answer_text:
            return answer_text
        return numeric_traceability_context_processor(answer_text, source_docs, ctx, request_headers)

    app = create_genie_app(
        city_id="rivne",
        title="Rivne Energy Advisory AI Assistant (GENIE.AI + OPEA)",
        store=store,
        glossary=build_rivne_glossary(),
        domain_router=router,
        system_prompt=RIVNE_SYSTEM_PROMPT,
        abstention_message=RIVNE_ABSTENTION_MESSAGE,
        localized_abstention={"uk": RIVNE_ABSTENTION_MESSAGE_UK},
        context_post_processor=numeric_traceability_context_processor,
        post_translate_context_processor=post_translate_numeric_processor,
        extra_chunks_provider=profile_scenario_chunks_provider,
        source_resolver=resolve_profile_run_source,
        allow_anonymous_chat=True,
        allowed_languages={"uk", "en"},
        auth_mode=auth_mode,
    )
    app.state.domain_store = domain_store
    return app


app = build_app(db_path=os.getenv("GENIE_DOMAIN_DB_PATH") or os.getenv("RIVNE_DB_PATH", ":memory:"))
