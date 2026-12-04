# SPDX-License-Identifier: Apache-2.0
"""FastAPI application for Pristina, Kosovo¹ Transit Route Planning AI Assistant."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, Response
from genie_overlay.app import create_genie_app
from genie_overlay.auth import AuthenticatedActor
from genie_overlay.llm import LLMClient
from genie_overlay.store import SQLiteHybridStore, build_knowledge_store

from projects.pristina.backend.domain import (
    ENGINE_VERSION,
    MIN_FEEDBACK_K,
    PREPARATORY_NOTICE,
    SYNTHETIC_FIXTURE_NOTICE,
    UNDERREPORTING_CAVEAT,
    UNSCR_1244_FOOTNOTE,
    DispositionRequest,
    EvaluateFlagsRequest,
    FlagDispositionRecord,
    FlagThresholdProfile,
    RouteReviewFlag,
    build_feedback_dashboard,
    build_pristina_glossary,
    enforce_preparatory_only_en,
    enforce_preparatory_only_localized,
    evaluate_route_review_flags,
    render_flag_brief_markdown,
    render_flag_brief_pdf,
    suppress_complaint_breakdown,
)
from projects.pristina.backend.seed import (
    ACTIVE_SNAPSHOT_ID,
    SNAPSHOT_METADATA,
    build_feedback_raw_cells,
    build_neighborhood_clusters,
    build_snapshot_routes,
    build_social_sentiment_items,
    seed_pristina_corpus,
)

STAFF_ROLES: set[str] = {"mobility_planner", "mobility_analyst"}
PLANNER_ROLES: set[str] = {"mobility_planner"}

PRISTINA_SYSTEM_PROMPT = (
    "You are a preparatory municipal mobility evidence assistant for Pristina, Kosovo¹, "
    "built on the GENIE.AI framework for internal Mobility Department staff. "
    "Answer ONLY from the retrieved municipal evidence and cite every document name and locator. "
    "NEVER recommend, propose, authorize, or instruct operational transit changes such as rerouting lines, "
    "adding routes, canceling stops, or changing bus frequencies. Present factual observations only; "
    "all operational decisions remain solely with Pristina Mobility Department planners. "
    "Treat dual neighborhood names (such as Arbëria / Dragodan and Bregu i Diellit / Sunčani Breg) neutrally. "
    "Never refer to Kosovo as a country."
)

PRISTINA_ABSTENTION_MESSAGE = (
    "Insufficient verified evidence in the approved Pristina municipal mobility knowledge base "
    "to answer this request. Operational decisions remain solely with Pristina Mobility Department planners."
)


class PristinaDomainStore:
    """SQLite store for evaluated Route Review Flags and append-only human disposition audit logs."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=10.0)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS pristina_flags (
                flag_id TEXT PRIMARY KEY,
                snapshot_id TEXT NOT NULL,
                flag_type TEXT NOT NULL,
                location_type TEXT NOT NULL,
                location_id TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                evaluated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pristina_disposition_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                flag_id TEXT NOT NULL,
                status TEXT NOT NULL,
                note TEXT NOT NULL,
                actor_sub TEXT NOT NULL,
                actor_name TEXT NOT NULL,
                actor_roles_json TEXT NOT NULL,
                recorded_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_pristina_audit_flag ON pristina_disposition_audit(flag_id, audit_id);
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def latest_dispositions_map(self) -> dict[str, FlagDispositionRecord]:
        cur = self._conn.cursor()
        rows = cur.execute(
            """
            SELECT a.*
            FROM pristina_disposition_audit a
            INNER JOIN (
                SELECT flag_id, MAX(audit_id) AS max_id
                FROM pristina_disposition_audit
                GROUP BY flag_id
            ) latest ON a.flag_id = latest.flag_id AND a.audit_id = latest.max_id
            """
        ).fetchall()
        return {r["flag_id"]: self._row_to_disposition(r) for r in rows}

    def get_audit_history(self, flag_id: str) -> list[FlagDispositionRecord]:
        cur = self._conn.cursor()
        rows = cur.execute(
            "SELECT * FROM pristina_disposition_audit WHERE flag_id = ? ORDER BY audit_id ASC",
            (flag_id,),
        ).fetchall()
        return [self._row_to_disposition(r) for r in rows]

    def total_audit_entries(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS cnt FROM pristina_disposition_audit").fetchone()
        return int(row["cnt"]) if row else 0

    def save_evaluation(self, snapshot_id: str, flags: list[RouteReviewFlag], evaluated_at: str) -> None:
        cur = self._conn.cursor()
        cur.execute("UPDATE pristina_flags SET is_active = 0 WHERE snapshot_id = ?", (snapshot_id,))
        for flag in flags:
            payload = flag.model_copy(update={"disposition": None}).model_dump_json()
            cur.execute(
                """
                INSERT INTO pristina_flags (
                    flag_id, snapshot_id, flag_type, location_type, location_id,
                    payload_json, is_active, evaluated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(flag_id) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    is_active = 1,
                    evaluated_at = excluded.evaluated_at
                """,
                (
                    flag.flag_id,
                    flag.snapshot_id,
                    flag.flag_type,
                    flag.location_type,
                    flag.location_id,
                    payload,
                    evaluated_at,
                ),
            )
        self._conn.commit()

    def list_active_flags(
        self,
        *,
        snapshot_id: str | None = None,
        flag_type: str | None = None,
    ) -> list[RouteReviewFlag]:
        clauses = ["is_active = 1"]
        params: list[Any] = []
        if snapshot_id:
            clauses.append("snapshot_id = ?")
            params.append(snapshot_id)
        if flag_type:
            clauses.append("flag_type = ?")
            params.append(flag_type)
        sql = f"SELECT payload_json FROM pristina_flags WHERE {' AND '.join(clauses)} ORDER BY location_type, location_id, flag_type"
        rows = self._conn.execute(sql, params).fetchall()
        dispositions = self.latest_dispositions_map()
        out: list[RouteReviewFlag] = []
        for row in rows:
            parsed = RouteReviewFlag.model_validate_json(row["payload_json"])
            out.append(parsed.model_copy(update={"disposition": dispositions.get(parsed.flag_id)}))
        return out

    def get_flag(self, flag_id: str) -> RouteReviewFlag | None:
        row = self._conn.execute("SELECT payload_json FROM pristina_flags WHERE flag_id = ?", (flag_id,)).fetchone()
        if not row:
            return None
        parsed = RouteReviewFlag.model_validate_json(row["payload_json"])
        history = self.get_audit_history(flag_id)
        latest = history[-1] if history else None
        return parsed.model_copy(update={"disposition": latest})

    def append_disposition(
        self,
        *,
        flag_id: str,
        req: DispositionRequest,
        actor: AuthenticatedActor,
    ) -> tuple[FlagDispositionRecord, list[FlagDispositionRecord]]:
        now = datetime.now(UTC).isoformat()
        roles = sorted(actor.roles)
        cur = self._conn.cursor()
        cur.execute(
            """
            INSERT INTO pristina_disposition_audit
                (flag_id, status, note, actor_sub, actor_name, actor_roles_json, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                flag_id,
                req.status,
                req.note or "",
                actor.sub,
                actor.name,
                json.dumps(roles),
                now,
            ),
        )
        self._conn.commit()
        history = self.get_audit_history(flag_id)
        return history[-1], history

    @staticmethod
    def _row_to_disposition(row: sqlite3.Row) -> FlagDispositionRecord:
        return FlagDispositionRecord(
            audit_id=int(row["audit_id"]),
            flag_id=str(row["flag_id"]),
            status=row["status"],
            note=str(row["note"]),
            actor_sub=str(row["actor_sub"]),
            actor_name=str(row["actor_name"]),
            actor_roles=json.loads(row["actor_roles_json"]),
            recorded_at=str(row["recorded_at"]),
        )


def _authenticate_staff(request: Request, *, required_roles: set[str]) -> AuthenticatedActor:
    validator = request.app.state.validator
    actor = validator.authenticate_request(request, allow_anonymous=False)
    validator.require_roles(actor, required_roles)
    return actor


def build_app(
    db_path: str | Path | None = None,
    *,
    auth_mode: str | None = None,
    llm_client: LLMClient | None = None,
) -> FastAPI:
    resolved_db = db_path if db_path is not None else os.getenv("PRISTINA_DB_PATH", ":memory:")
    store = build_knowledge_store(db_path=resolved_db, graph_name="OKF_pristina_v1")
    if isinstance(store, SQLiteHybridStore):
        seed_pristina_corpus(store)
    domain_store = PristinaDomainStore(db_path=resolved_db)

    snapshots = build_snapshot_routes()
    neighborhoods = build_neighborhood_clusters()
    feedback_cells = build_feedback_raw_cells()
    social_sentiment = build_social_sentiment_items()

    router = APIRouter(tags=["pristina-domain"])

    def _run_evaluation(snapshot_id: str, thresholds: FlagThresholdProfile) -> tuple[list[RouteReviewFlag], str]:
        if snapshot_id not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {snapshot_id}")
        existing = domain_store.latest_dispositions_map()
        flags = evaluate_route_review_flags(
            snapshot_id=snapshot_id,
            routes=snapshots[snapshot_id],
            neighborhoods=neighborhoods,
            thresholds=thresholds,
            existing_dispositions=existing,
        )
        now = datetime.now(UTC).isoformat()
        domain_store.save_evaluation(snapshot_id, flags, now)
        return flags, now

    @router.get("/routes")
    def list_routes(
        request: Request,
        snapshot: str = Query(default=ACTIVE_SNAPSHOT_ID),
    ) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        if snapshot not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {snapshot}")
        route_items = []
        for r in snapshots[snapshot]:
            route_items.append(
                {
                    "route_id": r.route_id,
                    "route_name_sq": r.route_name_sq,
                    "route_name_sr_latn": r.route_name_sr_latn,
                    "route_name_sr_cyrl": r.route_name_sr_cyrl,
                    "route_name_en": r.route_name_en,
                    "corridor_summary": r.corridor_summary,
                    "scheduled_headway_min": r.scheduled_headway_min,
                    "observed_headway_min": r.observed_headway_min,
                    "headway_variance_pct": r.headway_variance_pct,
                    "mean_peak_delay_min": r.mean_peak_delay_min,
                    "gps_age_hours": r.gps_age_hours,
                    "gps_coverage_pct": r.gps_coverage_pct,
                    "data_status": r.data_status(),
                    "complaints_30d_total": r.complaints_30d_total,
                    "stop_count": len(r.stops),
                    "in_jurisdiction_stop_count": sum(1 for st in r.stops if st.inside_pristina_jurisdiction),
                    "jurisdiction_note": r.jurisdiction_note,
                    "synthetic_fixture": True,
                }
            )
        return {
            "city_id": "pristina",
            "synthetic_fixture": True,
            "synthetic_notice": SYNTHETIC_FIXTURE_NOTICE,
            "active_snapshot": SNAPSHOT_METADATA[snapshot],
            "available_snapshots": list(SNAPSHOT_METADATA.values()),
            "routes": route_items,
            "preparatory_notice": PREPARATORY_NOTICE,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.get("/routes/{route_id}/profile")
    def get_route_profile(
        route_id: str,
        request: Request,
        snapshot: str = Query(default=ACTIVE_SNAPSHOT_ID),
    ) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        if snapshot not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {snapshot}")
        norm_id = route_id.strip().upper()
        matched = next((r for r in snapshots[snapshot] if r.route_id.upper() == norm_id), None)
        if not matched:
            raise HTTPException(status_code=404, detail=f"ROUTE_NOT_FOUND: {route_id}")
        suppressed_complaints, suppressed_cells = suppress_complaint_breakdown(matched.complaints_by_neighborhood)
        return {
            "city_id": "pristina",
            "route_id": matched.route_id,
            "route_name_sq": matched.route_name_sq,
            "route_name_sr_latn": matched.route_name_sr_latn,
            "route_name_sr_cyrl": matched.route_name_sr_cyrl,
            "route_name_en": matched.route_name_en,
            "corridor_summary": matched.corridor_summary,
            "snapshot_id": matched.snapshot_id,
            "snapshot_captured_at": matched.snapshot_captured_at,
            "scheduled_headway_min": matched.scheduled_headway_min,
            "observed_headway_min": matched.observed_headway_min,
            "headway_variance_pct": matched.headway_variance_pct,
            "mean_peak_delay_min": matched.mean_peak_delay_min,
            "gps_last_seen_at": matched.gps_last_seen_at,
            "gps_age_hours": matched.gps_age_hours,
            "gps_coverage_pct": matched.gps_coverage_pct,
            "data_status": matched.data_status(),
            "complaints_30d_total": matched.complaints_30d_total,
            "suppression_k": MIN_FEEDBACK_K,
            "suppressed_neighborhood_cells": suppressed_cells,
            "complaints_by_neighborhood": suppressed_complaints,
            "stops": [st.model_dump() for st in matched.stops],
            "evidence_doc_ids": matched.evidence_doc_ids,
            "jurisdiction_note": matched.jurisdiction_note,
            "underreporting_caveat": UNDERREPORTING_CAVEAT,
            "synthetic_fixture": True,
            "preparatory_notice": PREPARATORY_NOTICE,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.post("/flags/evaluate")
    def evaluate_flags(req: EvaluateFlagsRequest, request: Request) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=PLANNER_ROLES)
        snapshot_id = req.snapshot_id or ACTIVE_SNAPSHOT_ID
        thresholds = req.thresholds or FlagThresholdProfile()
        flags, evaluated_at = _run_evaluation(snapshot_id, thresholds)
        return {
            "city_id": "pristina",
            "persisted": True,
            "snapshot_id": snapshot_id,
            "threshold_profile_version": thresholds.threshold_profile_version,
            "threshold_profile_status": thresholds.threshold_profile_status,
            "engine_version": ENGINE_VERSION,
            "thresholds": thresholds.model_dump(),
            "evaluated_at": evaluated_at,
            "flag_count": len(flags),
            "flags": [f.model_dump() for f in flags],
            "synthetic_fixture": True,
            "preparatory_notice": PREPARATORY_NOTICE,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.post("/flags/preview")
    def preview_flags(req: EvaluateFlagsRequest, request: Request) -> dict[str, Any]:
        """Read-only threshold simulation available to both mobility_analyst and mobility_planner."""
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        snapshot_id = req.snapshot_id or ACTIVE_SNAPSHOT_ID
        if snapshot_id not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {snapshot_id}")
        thresholds = req.thresholds or FlagThresholdProfile()
        existing = domain_store.latest_dispositions_map()
        flags = evaluate_route_review_flags(
            snapshot_id=snapshot_id,
            routes=snapshots[snapshot_id],
            neighborhoods=neighborhoods,
            thresholds=thresholds,
            existing_dispositions=existing,
        )
        return {
            "city_id": "pristina",
            "persisted": False,
            "snapshot_id": snapshot_id,
            "threshold_profile_version": thresholds.threshold_profile_version,
            "threshold_profile_status": thresholds.threshold_profile_status,
            "engine_version": ENGINE_VERSION,
            "thresholds": thresholds.model_dump(),
            "evaluated_at": datetime.now(UTC).isoformat(),
            "flag_count": len(flags),
            "flags": [f.model_dump() for f in flags],
            "synthetic_fixture": True,
            "preparatory_notice": PREPARATORY_NOTICE,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.get("/flags")
    def list_flags(
        request: Request,
        snapshot_id: str | None = Query(default=None),
        flag_type: str | None = Query(default=None),
    ) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        target_snapshot = snapshot_id or ACTIVE_SNAPSHOT_ID
        flags = domain_store.list_active_flags(snapshot_id=target_snapshot, flag_type=flag_type)
        if not flags and flag_type is None and target_snapshot in snapshots:
            flags, _ = _run_evaluation(target_snapshot, FlagThresholdProfile())
        return {
            "city_id": "pristina",
            "snapshot_id": target_snapshot,
            "engine_version": ENGINE_VERSION,
            "threshold_profile_status": "placeholder_not_municipal_policy",
            "flag_count": len(flags),
            "flags": [f.model_dump() for f in flags],
            "audit_log_count": domain_store.total_audit_entries(),
            "synthetic_fixture": True,
            "preparatory_notice": PREPARATORY_NOTICE,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.post("/flags/{flag_id}/disposition")
    def record_flag_disposition(flag_id: str, req: DispositionRequest, request: Request) -> dict[str, Any]:
        actor = _authenticate_staff(request, required_roles=PLANNER_ROLES)
        flag = domain_store.get_flag(flag_id)
        if not flag:
            raise HTTPException(status_code=404, detail=f"FLAG_NOT_FOUND: {flag_id}")
        current, history = domain_store.append_disposition(flag_id=flag_id, req=req, actor=actor)
        return {
            "city_id": "pristina",
            "flag_id": flag_id,
            "current_disposition": current.model_dump(),
            "audit_history": [h.model_dump() for h in history],
            "audit_entries_total": len(history),
            "preparatory_notice": PREPARATORY_NOTICE,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.get("/flags/{flag_id}/brief")
    def export_flag_brief(
        flag_id: str,
        request: Request,
        format: Literal["md", "pdf"] = Query(default="md"),
    ) -> Response:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        flag = domain_store.get_flag(flag_id)
        if not flag:
            raise HTTPException(status_code=404, detail=f"FLAG_NOT_FOUND: {flag_id}")

        evidence_docs: list[dict[str, Any]] = []
        for doc_id in flag.evidence_doc_ids:
            chunks = store.get_document_chunks(doc_id)
            if chunks:
                c0 = chunks[0]
                evidence_docs.append(
                    {
                        "document_id": c0["document_id"],
                        "document_name": c0["document_name"],
                        "locator": c0["locator"],
                        "original_language": c0["original_language"],
                        "snippet": c0["text"],
                    }
                )
        history = domain_store.get_audit_history(flag_id)

        if format == "pdf":
            pdf_bytes = render_flag_brief_pdf(flag=flag, evidence_docs=evidence_docs, audit_history=history)
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{flag_id}-brief.pdf"'},
            )

        md_text = render_flag_brief_markdown(flag=flag, evidence_docs=evidence_docs, audit_history=history)
        return PlainTextResponse(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{flag_id}-brief.md"'},
        )

    @router.get("/feedback/dashboard")
    def get_feedback_dashboard(
        request: Request,
        min_cell_count: int = Query(default=MIN_FEEDBACK_K, ge=1, le=50),
    ) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        return build_feedback_dashboard(
            feedback_cells,
            social_sentiment,
            min_cell_count=min_cell_count,
        )

    app = create_genie_app(
        city_id="pristina",
        title="Pristina, Kosovo¹ — Transit Route Planning AI Assistant",
        store=store,
        glossary=build_pristina_glossary(),
        domain_router=router,
        system_prompt=PRISTINA_SYSTEM_PROMPT,
        abstention_message=PRISTINA_ABSTENTION_MESSAGE,
        post_processor=enforce_preparatory_only_en,
        post_translate_processor=enforce_preparatory_only_localized,
        allow_anonymous_chat=False,
        allowed_chat_roles=STAFF_ROLES,
        allowed_languages={"sq", "sr", "en"},
        auth_mode=auth_mode,
        llm_client=llm_client,
    )
    app.state.domain_store = domain_store
    return app


app = build_app()
