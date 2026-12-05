# SPDX-License-Identifier: Apache-2.0
"""FastAPI application for Pristina, Kosovo¹ Transit Route Planning AI Assistant."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, Response
from genie_overlay.app import create_genie_app
from genie_overlay.auth import AuthenticatedActor
from genie_overlay.geo import haversine_m
from genie_overlay.llm import LLMClient
from genie_overlay.store import SQLiteHybridStore, build_knowledge_store

from projects.pristina.backend.domain import (
    ENGINE_VERSION,
    MIN_FEEDBACK_K,
    PREPARATORY_NOTICE,
    SYNTHETIC_FIXTURE_NOTICE,
    UNDERREPORTING_CAVEAT,
    UNSCR_1244_FOOTNOTE,
    BriefLanguage,
    DispositionRequest,
    EvaluateFlagsRequest,
    FlagDispositionRecord,
    FlagThresholdProfile,
    RouteReviewFlag,
    build_feedback_dashboard,
    build_pristina_glossary,
    diff_snapshots,
    enforce_preparatory_only_en,
    enforce_preparatory_only_localized,
    evaluate_route_review_flags,
    render_flag_brief_markdown,
    render_flag_brief_pdf,
    render_route_packet_markdown,
    render_route_packet_pdf,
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

PRISTINA_ABSTENTION_MESSAGE_I18N = {
    "sq": (
        "Nuk ka prova të mjaftueshme të verifikuara në bazën e njohurive të miratuar të mobilitetit të Prishtinës "
        "për t'iu përgjigjur kësaj kërkese. Vendimet operacionale mbeten vetëm te planifikuesit e Departamentit të "
        "Mobilitetit të Prishtinës."
    ),
    "sr": (
        "У одобреној бази знања о мобилности Приштине нема довољно проверених доказа за одговор на овај упит. "
        "Оперативне одлуке остају искључиво у надлежности планера Одељења за мобилност Приштине."
    ),
}


class PristinaDomainStore:
    """SQLite store for immutable Route Review Flag revisions and append-only human disposition audit logs."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=10.0)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS pristina_flags (
                    flag_id TEXT PRIMARY KEY,
                    revision_id TEXT NOT NULL DEFAULT '',
                    snapshot_id TEXT NOT NULL,
                    flag_type TEXT NOT NULL,
                    location_type TEXT NOT NULL,
                    location_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    evaluated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pristina_flag_revisions (
                    revision_id TEXT PRIMARY KEY,
                    flag_id TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    evidence_snapshot_json TEXT,
                    evaluated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pristina_revs_flag ON pristina_flag_revisions(flag_id, evaluated_at);
                CREATE TABLE IF NOT EXISTS pristina_eval_runs (
                    snapshot_id TEXT PRIMARY KEY,
                    evaluated_at TEXT NOT NULL,
                    flag_count INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pristina_disposition_audit (
                    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    flag_id TEXT NOT NULL,
                    revision_id TEXT NOT NULL DEFAULT '',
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
            # Lightweight migration for existing SQLite files created before revision_id / evidence_snapshot_json.
            for tbl, col, ddl in (
                ("pristina_flags", "revision_id", "TEXT NOT NULL DEFAULT ''"),
                ("pristina_disposition_audit", "revision_id", "TEXT NOT NULL DEFAULT ''"),
                ("pristina_flag_revisions", "evidence_snapshot_json", "TEXT"),
            ):
                existing_cols = {r["name"] for r in cur.execute(f"PRAGMA table_info({tbl})").fetchall()}
                if col not in existing_cols:
                    cur.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {ddl}")
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def has_snapshot_flags(self, snapshot_id: str) -> bool:
        with self._lock:
            eval_row = self._conn.execute(
                "SELECT 1 FROM pristina_eval_runs WHERE snapshot_id = ? LIMIT 1",
                (snapshot_id,),
            ).fetchone()
            if eval_row is not None:
                return True
            row = self._conn.execute(
                "SELECT 1 FROM pristina_flags WHERE snapshot_id = ? LIMIT 1",
                (snapshot_id,),
            ).fetchone()
            return row is not None

    def latest_dispositions_map(self) -> dict[str, FlagDispositionRecord]:
        with self._lock:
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

    def all_dispositions_by_flag(self) -> dict[str, list[FlagDispositionRecord]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM pristina_disposition_audit ORDER BY audit_id ASC"
            ).fetchall()
            out: dict[str, list[FlagDispositionRecord]] = {}
            for r in rows:
                rec = self._row_to_disposition(r)
                out.setdefault(rec.flag_id, []).append(rec)
            return out

    def get_audit_history(self, flag_id: str, *, revision_id: str | None = None) -> list[FlagDispositionRecord]:
        with self._lock:
            cur = self._conn.cursor()
            if revision_id:
                rows = cur.execute(
                    "SELECT * FROM pristina_disposition_audit WHERE flag_id = ? AND revision_id = ? ORDER BY audit_id ASC",
                    (flag_id, revision_id),
                ).fetchall()
            else:
                rows = cur.execute(
                    "SELECT * FROM pristina_disposition_audit WHERE flag_id = ? ORDER BY audit_id ASC",
                    (flag_id,),
                ).fetchall()
            return [self._row_to_disposition(r) for r in rows]

    def total_audit_entries(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS cnt FROM pristina_disposition_audit").fetchone()
            return int(row["cnt"]) if row else 0

    def save_evaluation(
        self,
        snapshot_id: str,
        flags: list[RouteReviewFlag],
        evaluated_at: str,
        evidence_by_flag: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute(
                """
                INSERT INTO pristina_eval_runs (snapshot_id, evaluated_at, flag_count)
                VALUES (?, ?, ?)
                ON CONFLICT(snapshot_id) DO UPDATE SET
                    evaluated_at = excluded.evaluated_at,
                    flag_count = excluded.flag_count
                """,
                (snapshot_id, evaluated_at, len(flags)),
            )
            cur.execute("UPDATE pristina_flags SET is_active = 0 WHERE snapshot_id = ?", (snapshot_id,))
            ev_map = evidence_by_flag or {}
            for flag in flags:
                payload = flag.model_copy(update={"disposition": None, "disposition_history": []}).model_dump_json()
                ev_json = json.dumps(ev_map.get(flag.flag_id, []), ensure_ascii=False)
                # Append-only immutable revision store: historical signed revisions & pinned evidence are NEVER overwritten.
                cur.execute(
                    """
                    INSERT OR IGNORE INTO pristina_flag_revisions (
                        revision_id, flag_id, snapshot_id, payload_json, evidence_snapshot_json, evaluated_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (flag.revision_id, flag.flag_id, flag.snapshot_id, payload, ev_json, evaluated_at),
                )
                cur.execute(
                    """
                    INSERT INTO pristina_flags (
                        flag_id, revision_id, snapshot_id, flag_type, location_type, location_id,
                        payload_json, is_active, evaluated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                    ON CONFLICT(flag_id) DO UPDATE SET
                        revision_id = excluded.revision_id,
                        payload_json = excluded.payload_json,
                        is_active = 1,
                        evaluated_at = excluded.evaluated_at
                    """,
                    (
                        flag.flag_id,
                        flag.revision_id,
                        flag.snapshot_id,
                        flag.flag_type,
                        flag.location_type,
                        flag.location_id,
                        payload,
                        evaluated_at,
                    ),
                )
            self._conn.commit()

    def get_pinned_evidence(self, flag_id: str, revision_id: str) -> list[dict[str, Any]] | None:
        """Return captured evidence list (including [] when explicitly captured empty), or None for legacy NULL rows."""
        with self._lock:
            row = self._conn.execute(
                "SELECT evidence_snapshot_json FROM pristina_flag_revisions WHERE flag_id = ? AND revision_id = ?",
                (flag_id, revision_id),
            ).fetchone()
            if not row or row["evidence_snapshot_json"] is None:
                return None
            try:
                data = json.loads(row["evidence_snapshot_json"])
                return list(data) if isinstance(data, list) else None
            except Exception:
                return None

    @staticmethod
    def _latest_for_revision(
        history: list[FlagDispositionRecord],
        revision_id: str,
    ) -> FlagDispositionRecord | None:
        matching = [rec for rec in history if rec.revision_id == revision_id]
        return matching[-1] if matching else None

    def list_active_flags(
        self,
        *,
        snapshot_id: str | None = None,
        flag_type: str | None = None,
    ) -> list[RouteReviewFlag]:
        with self._lock:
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
            all_hist = self.all_dispositions_by_flag()
            out: list[RouteReviewFlag] = []
            for row in rows:
                parsed = RouteReviewFlag.model_validate_json(row["payload_json"])
                hist = all_hist.get(parsed.flag_id, [])
                out.append(
                    parsed.model_copy(
                        update={
                            "disposition": self._latest_for_revision(hist, parsed.revision_id),
                            "disposition_history": hist,
                        }
                    )
                )
            return out

    def get_flag(self, flag_id: str, *, revision_id: str | None = None) -> RouteReviewFlag | None:
        with self._lock:
            if revision_id:
                row = self._conn.execute(
                    "SELECT payload_json FROM pristina_flag_revisions WHERE flag_id = ? AND revision_id = ?",
                    (flag_id, revision_id),
                ).fetchone()
            else:
                row = self._conn.execute("SELECT payload_json FROM pristina_flags WHERE flag_id = ?", (flag_id,)).fetchone()
            if not row:
                return None
            parsed = RouteReviewFlag.model_validate_json(row["payload_json"])
            history = self.get_audit_history(flag_id)
            latest = self._latest_for_revision(history, parsed.revision_id)
            return parsed.model_copy(update={"disposition": latest, "disposition_history": history})

    def list_flag_revisions(self, flag_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT revision_id, snapshot_id, evaluated_at FROM pristina_flag_revisions WHERE flag_id = ? ORDER BY evaluated_at ASC",
                (flag_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def append_disposition(
        self,
        *,
        flag_id: str,
        req: DispositionRequest,
        actor: AuthenticatedActor,
    ) -> tuple[str, FlagDispositionRecord, list[FlagDispositionRecord]]:
        """Atomically verify flag is active and matches expected_revision_id before appending disposition."""
        with self._lock:
            row = self._conn.execute(
                "SELECT revision_id, is_active FROM pristina_flags WHERE flag_id = ?",
                (flag_id,),
            ).fetchone()
            if not row:
                raise LookupError(f"FLAG_NOT_FOUND: {flag_id}")
            if int(row["is_active"]) != 1:
                raise RuntimeError(
                    f"FLAG_SUPERSEDED: Flag '{flag_id}' is no longer active under the latest snapshot evaluation."
                )
            live_revision = str(row["revision_id"])
            if req.expected_revision_id != live_revision:
                raise ValueError(
                    f"REVISION_CONFLICT: expected_revision_id='{req.expected_revision_id}' "
                    f"does not match active revision '{live_revision}'. Reload flags before signing."
                )
            now = datetime.now(UTC).isoformat()
            roles = sorted(actor.roles)
            cur = self._conn.cursor()
            cur.execute(
                """
                INSERT INTO pristina_disposition_audit
                    (flag_id, revision_id, status, note, actor_sub, actor_name, actor_roles_json, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    flag_id,
                    live_revision,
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
            return live_revision, history[-1], history

    @staticmethod
    def _row_to_disposition(row: sqlite3.Row) -> FlagDispositionRecord:
        return FlagDispositionRecord(
            audit_id=int(row["audit_id"]),
            flag_id=str(row["flag_id"]),
            revision_id=str(row["revision_id"] or ""),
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
    resolved_db = (
        db_path
        if db_path is not None
        else (os.getenv("GENIE_DOMAIN_DB_PATH") or os.getenv("PRISTINA_DB_PATH", ":memory:"))
    )
    store = build_knowledge_store(db_path=resolved_db, graph_name="OKF_pristina_v1")
    if isinstance(store, SQLiteHybridStore):
        seed_pristina_corpus(store)
    domain_store = PristinaDomainStore(db_path=resolved_db)

    snapshots = build_snapshot_routes()
    neighborhoods = build_neighborhood_clusters()
    feedback_cells = build_feedback_raw_cells()
    social_sentiment = build_social_sentiment_items()

    def _collect_all_evidence_chunks(doc_ids: list[str]) -> list[dict[str, Any]]:
        evidence_docs: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, str]] = set()
        for doc_id in doc_ids:
            for chunk in store.get_document_chunks(doc_id):
                key = (str(chunk["document_id"]), str(chunk.get("locator", "sec-1")))
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                meta = chunk.get("metadata") or {}
                english = str(chunk.get("text") or "")
                original = str(chunk.get("original_text") or "").strip()
                original_language = chunk.get("original_language") or chunk.get("language") or "en"
                has_distinct_original = original_language != "en" and bool(original) and original != english.strip()
                evidence_docs.append(
                    {
                        "document_id": chunk["document_id"],
                        "document_name": chunk["document_name"],
                        "locator": chunk.get("locator", "sec-1"),
                        "original_language": original_language,
                        "snippet": english,
                        "original_text": original if has_distinct_original else "",
                        "original_excerpt": meta.get("original_excerpt") or (original if has_distinct_original else ""),
                    }
                )
        return evidence_docs

    def _run_evaluation(snapshot_id: str, thresholds: FlagThresholdProfile) -> tuple[list[RouteReviewFlag], str]:
        if snapshot_id not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {snapshot_id}")
        flags = evaluate_route_review_flags(
            snapshot_id=snapshot_id,
            routes=snapshots[snapshot_id],
            neighborhoods=neighborhoods,
            thresholds=thresholds,
            existing_dispositions=None,
        )
        now = datetime.now(UTC).isoformat()
        evidence_by_flag = {f.flag_id: _collect_all_evidence_chunks(f.evidence_doc_ids) for f in flags}
        domain_store.save_evaluation(snapshot_id, flags, now, evidence_by_flag=evidence_by_flag)
        all_hist = domain_store.all_dispositions_by_flag()
        hydrated = [
            f.model_copy(
                update={
                    "disposition": domain_store._latest_for_revision(all_hist.get(f.flag_id, []), f.revision_id),
                    "disposition_history": all_hist.get(f.flag_id, []),
                }
            )
            for f in flags
        ]
        return hydrated, now

    # Seed default active snapshot ONCE at startup so GET /flags is strictly read-only.
    if not domain_store.has_snapshot_flags(ACTIVE_SNAPSHOT_ID):
        _run_evaluation(ACTIVE_SNAPSHOT_ID, FlagThresholdProfile())

    router = APIRouter(tags=["pristina-domain"])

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
                    "complaints_30d_total": f"<{MIN_FEEDBACK_K} (suppressed)" if r.complaints_30d_total < MIN_FEEDBACK_K else r.complaints_30d_total,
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

    @router.get("/spatial/corridors")
    def get_spatial_corridors(
        request: Request,
        snapshot: str = Query(default=ACTIVE_SNAPSHOT_ID),
        catchment_m: float = Query(default=500.0, ge=100.0, le=3000.0),
    ) -> dict[str, Any]:
        """Return stop coordinates, corridor polylines, and catchment distances for zero-border SVG visualization."""
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        if snapshot not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {snapshot}")
        routes = snapshots[snapshot]
        in_jur_stops = [(r.route_id, st) for r in routes for st in r.stops if st.inside_pristina_jurisdiction]
        nbh_items: list[dict[str, Any]] = []
        for nbh in neighborhoods:
            nearest_m = min(
                (haversine_m(nbh.lon, nbh.lat, st.lon, st.lat) for _, st in in_jur_stops),
                default=0.0,
            )
            suppressed = nbh.complaints_30d < MIN_FEEDBACK_K
            nbh_items.append(
                {
                    "neighborhood_id": nbh.neighborhood_id,
                    "name_sq": nbh.name_sq,
                    "name_sr_latn": nbh.name_sr_latn,
                    "name_sr_cyrl": nbh.name_sr_cyrl,
                    "lon": nbh.lon,
                    "lat": nbh.lat,
                    "nearest_stop_distance_m": round(nearest_m, 1),
                    "outside_catchment": round(nearest_m, 1) > catchment_m,
                    "complaints_30d_display": f"<{MIN_FEEDBACK_K} (suppressed)" if suppressed else str(nbh.complaints_30d),
                    "growth_note": nbh.growth_note,
                }
            )
        return {
            "city_id": "pristina",
            "snapshot_id": snapshot,
            "catchment_walk_radius_m": catchment_m,
            "borders_drawn": False,
            "routes": [
                {
                    "route_id": r.route_id,
                    "label": f"Line {r.route_id}",
                    "data_status": r.data_status(),
                    "headway_variance_pct": r.headway_variance_pct,
                    "stops": [st.model_dump() for st in r.stops],
                }
                for r in routes
            ],
            "neighborhoods": nbh_items,
            "synthetic_fixture": True,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.get("/snapshots/diff")
    def get_snapshots_diff(
        request: Request,
        from_snapshot: str = Query(default="2026-10-w4"),
        to_snapshot: str = Query(default=ACTIVE_SNAPSHOT_ID),
    ) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        if from_snapshot not in snapshots or to_snapshot not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {from_snapshot} -> {to_snapshot}")
        return diff_snapshots(
            from_snapshot_id=from_snapshot,
            to_snapshot_id=to_snapshot,
            from_routes=snapshots[from_snapshot],
            to_routes=snapshots[to_snapshot],
            neighborhoods=neighborhoods,
        )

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
            "complaints_30d_total": f"<{MIN_FEEDBACK_K} (suppressed)" if matched.complaints_30d_total < MIN_FEEDBACK_K else matched.complaints_30d_total,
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

    @router.get("/routes/{route_id}/brief")
    def export_route_committee_packet(
        route_id: str,
        request: Request,
        format: Literal["md", "pdf"] = Query(default="pdf"),
        lang: BriefLanguage = Query(default="en"),
        snapshot: str = Query(default=ACTIVE_SNAPSHOT_ID),
    ) -> Response:
        """Export a consolidated Monday Committee Packet for a bus route (all flags, stops, citations, audit trail)."""
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        if snapshot not in snapshots:
            raise HTTPException(status_code=404, detail=f"UNKNOWN_SNAPSHOT: {snapshot}")
        norm_id = route_id.strip().upper()
        matched = next((r for r in snapshots[snapshot] if r.route_id.upper() == norm_id), None)
        if not matched:
            raise HTTPException(status_code=404, detail=f"ROUTE_NOT_FOUND: {route_id}")
        active_flags = domain_store.list_active_flags(snapshot_id=snapshot)
        if not active_flags:
            active_flags = evaluate_route_review_flags(
                snapshot_id=snapshot,
                routes=snapshots[snapshot],
                neighborhoods=neighborhoods,
                thresholds=FlagThresholdProfile(),
                existing_dispositions=domain_store.latest_dispositions_map(),
            )
        route_flags = [f for f in active_flags if f.location_type == "route" and f.location_id.upper() == norm_id]
        doc_ids = list(dict.fromkeys(matched.evidence_doc_ids + [d for f in route_flags for d in f.evidence_doc_ids]))
        evidence_docs = _collect_all_evidence_chunks(doc_ids)
        audit_by_flag = {f.flag_id: domain_store.get_audit_history(f.flag_id) for f in route_flags}

        if format == "pdf":
            pdf_bytes = render_route_packet_pdf(
                route=matched,
                route_flags=route_flags,
                evidence_docs=evidence_docs,
                audit_by_flag=audit_by_flag,
                lang=lang,
            )
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="pristina-line-{matched.route_id}-{lang}-packet.pdf"'},
            )
        md_text = render_route_packet_markdown(
            route=matched,
            route_flags=route_flags,
            evidence_docs=evidence_docs,
            audit_by_flag=audit_by_flag,
            lang=lang,
        )
        return PlainTextResponse(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="pristina-line-{matched.route_id}-{lang}-packet.md"'},
        )

    @router.get("/documents/{doc_id}/chunks")
    def get_evidence_document_chunks(doc_id: str, request: Request) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        chunks = _collect_all_evidence_chunks([doc_id])
        if not chunks:
            raise HTTPException(status_code=404, detail=f"DOCUMENT_NOT_FOUND: {doc_id}")
        return {"city_id": "pristina", "document_id": doc_id, "chunks": chunks, "footnote": UNSCR_1244_FOOTNOTE}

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
        all_hist = domain_store.all_dispositions_by_flag()
        flags = [
            f.model_copy(
                update={
                    "disposition": domain_store._latest_for_revision(all_hist.get(f.flag_id, []), f.revision_id),
                    "disposition_history": all_hist.get(f.flag_id, []),
                }
            )
            for f in evaluate_route_review_flags(
                snapshot_id=snapshot_id,
                routes=snapshots[snapshot_id],
                neighborhoods=neighborhoods,
                thresholds=thresholds,
                existing_dispositions=None,
            )
        ]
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
        """Pure read-only flag listing; never mutates SQLite state."""
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        target_snapshot = snapshot_id or ACTIVE_SNAPSHOT_ID
        flags = domain_store.list_active_flags(snapshot_id=target_snapshot, flag_type=flag_type)
        persisted = True
        if not flags and not domain_store.has_snapshot_flags(target_snapshot) and target_snapshot in snapshots:
            persisted = False
            computed = evaluate_route_review_flags(
                snapshot_id=target_snapshot,
                routes=snapshots[target_snapshot],
                neighborhoods=neighborhoods,
                thresholds=FlagThresholdProfile(),
                existing_dispositions=domain_store.latest_dispositions_map(),
            )
            flags = [f for f in computed if not flag_type or f.flag_type == flag_type]
        return {
            "city_id": "pristina",
            "snapshot_id": target_snapshot,
            "persisted": persisted,
            "engine_version": ENGINE_VERSION,
            "threshold_profile_status": "placeholder_not_municipal_policy",
            "flag_count": len(flags),
            "flags": [f.model_dump() for f in flags],
            "audit_log_count": domain_store.total_audit_entries(),
            "synthetic_fixture": True,
            "preparatory_notice": PREPARATORY_NOTICE,
            "footnote": UNSCR_1244_FOOTNOTE,
        }

    @router.get("/flags/{flag_id}/revisions")
    def get_flag_revisions(flag_id: str, request: Request) -> dict[str, Any]:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        revs = domain_store.list_flag_revisions(flag_id)
        if not revs:
            raise HTTPException(status_code=404, detail=f"FLAG_NOT_FOUND: {flag_id}")
        return {"city_id": "pristina", "flag_id": flag_id, "revisions": revs}

    @router.post("/flags/{flag_id}/disposition")
    def record_flag_disposition(flag_id: str, req: DispositionRequest, request: Request) -> dict[str, Any]:
        actor = _authenticate_staff(request, required_roles=PLANNER_ROLES)
        try:
            live_revision, current, history = domain_store.append_disposition(
                flag_id=flag_id,
                req=req,
                actor=actor,
            )
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {
            "city_id": "pristina",
            "flag_id": flag_id,
            "revision_id": live_revision,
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
        lang: BriefLanguage = Query(default="en"),
        revision_id: str | None = Query(default=None),
    ) -> Response:
        _authenticate_staff(request, required_roles=STAFF_ROLES)
        flag = domain_store.get_flag(flag_id, revision_id=revision_id)
        if not flag:
            raise HTTPException(status_code=404, detail=f"FLAG_NOT_FOUND: {flag_id}")

        pinned = domain_store.get_pinned_evidence(flag_id, flag.revision_id)
        evidence_docs = pinned if pinned is not None else _collect_all_evidence_chunks(flag.evidence_doc_ids)
        history = domain_store.get_audit_history(flag_id, revision_id=revision_id)

        if format == "pdf":
            pdf_bytes = render_flag_brief_pdf(
                flag=flag,
                evidence_docs=evidence_docs,
                audit_history=history,
                lang=lang,
            )
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{flag_id}-{lang}-brief.pdf"'},
            )

        md_text = render_flag_brief_markdown(
            flag=flag,
            evidence_docs=evidence_docs,
            audit_history=history,
            lang=lang,
        )
        return PlainTextResponse(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{flag_id}-{lang}-brief.md"'},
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
        localized_abstention=PRISTINA_ABSTENTION_MESSAGE_I18N,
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
