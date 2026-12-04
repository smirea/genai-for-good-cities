# SPDX-License-Identifier: Apache-2.0
"""Skopje Green Infrastructure AI Assistant FastAPI application (GENIE.AI + OPEA overlay)."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from genie_overlay.app import create_genie_app
from genie_overlay.auth import AuthenticatedActor, KeycloakTokenValidator
from genie_overlay.dataprep import ExtractedUnit
from genie_overlay.store import SQLiteHybridStore, build_knowledge_store

from projects.skopje.backend.domain import (
    OKF_GRAPH_NAME,
    REVIEW_APPROVED_LABEL,
    DecisionRequest,
    DomainConflictError,
    DomainError,
    DomainNotFoundError,
    DomainPermissionError,
    DomainValidationError,
    ObligationStatusUpdateRequest,
    SkopjeDomainStore,
    UnsupportedCadFormatError,
    build_skopje_glossary,
    extract_units_from_upload,
    parse_permit_units,
)
from projects.skopje.backend.seed import seed_skopje_data

_MANIFEST_PATH = Path(__file__).resolve().parent.parent / "city.manifest.json"

SKOPJE_SYSTEM_PROMPT = (
    "You are the internal Green Infrastructure AI Assistant for PE Parks and Greenery and the City of Skopje "
    "(Град Скопје / Qyteti i Shkupit), built on the ITU GENIE.AI framework. "
    "Answer ONLY from the retrieved approved Green Cadastre records and reviewed permit documents "
    "(review_status_approved). Never count planned compensatory plantings as active trees in the official "
    "Green Cadastre until field-verified. Never issue permitting or enforcement determinations. "
    "Preserve botanical genus vs species precision (e.g., Tilia spp., Platanus spp., Platanus orientalis) "
    "and always cite document names and exact locators. Abstain clearly if approved evidence is insufficient."
)

SKOPJE_ABSTENTION_MESSAGE = (
    "Insufficient reviewed and approved evidence in the Skopje Green Cadastre knowledge base "
    "(review_status_approved) to answer this question. Unreviewed permit extractions are excluded "
    "from chat until verified and approved by authorized staff."
)


def _load_manifest() -> dict[str, Any]:
    return json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))


def _raise_http(exc: DomainError) -> None:
    payload = {"code": exc.code, "message": exc.message, **exc.detail}
    if isinstance(exc, DomainPermissionError):
        raise HTTPException(status_code=403, detail=payload) from exc
    if isinstance(exc, DomainNotFoundError):
        raise HTTPException(status_code=404, detail=payload) from exc
    if isinstance(exc, DomainConflictError):
        raise HTTPException(status_code=409, detail=payload) from exc
    if isinstance(exc, UnsupportedCadFormatError):
        raise HTTPException(status_code=415, detail=payload) from exc
    if isinstance(exc, DomainValidationError):
        raise HTTPException(status_code=422, detail=payload) from exc
    raise HTTPException(status_code=400, detail=payload) from exc


def build_app(
    *,
    db_path: str | Path | None = None,
    auth_mode: str | None = None,
    approver_roles: set[str] | None = None,
) -> FastAPI:
    manifest = _load_manifest()
    resolved_db = db_path if db_path is not None else os.getenv("SKOPJE_DB_PATH", ":memory:")
    resolved_approvers = set(approver_roles or manifest.get("approver_roles") or ["cadastre_approver"])
    allowed_roles = {r["id"] for r in manifest.get("roles", [])} | {"dataprep_admin"}
    allowed_languages = set(manifest.get("supported_languages", ["mk", "sq", "en"]))
    required_labels = list(manifest.get("okf", {}).get("required_chat_labels") or [REVIEW_APPROVED_LABEL])
    authorized_graphs = list(manifest.get("okf", {}).get("authorized_graphs") or [OKF_GRAPH_NAME])

    # Use AND label filtering so review_status_approved can never be bypassed by OR-ing another label.
    genie_store = build_knowledge_store(db_path=resolved_db, filter_strategy="AND", graph_name=OKF_GRAPH_NAME)
    domain_store = SkopjeDomainStore(db_path=resolved_db, approver_roles=resolved_approvers)
    if isinstance(genie_store, SQLiteHybridStore):
        seed_skopje_data(domain_store, genie_store)

    glossary = build_skopje_glossary()
    validator = KeycloakTokenValidator(auth_mode=auth_mode, city_id="skopje")
    lock = threading.RLock()

    def _staff_actor(request: Request) -> AuthenticatedActor:
        actor = validator.authenticate_request(request, allow_anonymous=False)
        validator.require_roles(actor, allowed_roles)
        return actor

    router = APIRouter(tags=["skopje-green-infrastructure"])

    @router.post("/documents/extract")
    async def extract_document(request: Request) -> dict[str, Any]:
        actor = _staff_actor(request)
        content_type = (request.headers.get("content-type") or "").lower()

        try:
            if "multipart/form-data" in content_type:
                form = await request.form()
                upload = form.get("file")
                permit_no = str(form.get("permit_no") or "").strip() or None
                issuing_authority = str(form.get("issuing_authority") or "").strip() or None
                language = str(form.get("language") or "mk").strip().lower()
                source_crs = str(form.get("source_crs") or "").strip() or None
                if upload is not None and hasattr(upload, "read"):
                    filename = getattr(upload, "filename", None) or "upload.txt"
                    raw_bytes = await upload.read()
                    units, method, flags, conf = extract_units_from_upload(filename, raw_bytes)
                else:
                    raw_text = str(form.get("text") or "").strip()
                    if not raw_text:
                        raise DomainValidationError("EMPTY_DOCUMENT", "Provide either a file upload or non-empty text.")
                    filename = str(form.get("source_filename") or "permit_input.txt")
                    units = [ExtractedUnit(locator="page:1", text=raw_text, metadata={"page": 1})]
                    method, flags, conf = "text_layer", [], 0.92
                coords_pair: tuple[float, float] | None = None
                if form.get("lon") and form.get("lat"):
                    try:
                        coords_pair = (float(str(form.get("lon"))), float(str(form.get("lat"))))
                    except ValueError as exc:
                        raise DomainValidationError("INVALID_COORDINATES", f"Non-numeric coordinates: {exc}") from exc
            else:
                try:
                    body = await request.json()
                except Exception as exc:
                    raise DomainValidationError("INVALID_JSON", f"Malformed JSON request body: {exc}") from exc
                if not isinstance(body, dict):
                    raise DomainValidationError("INVALID_PAYLOAD", "Expected JSON object.")
                raw_text = str(body.get("text") or "").strip()
                filename = str(body.get("source_filename") or "permit_fixture.txt")
                if filename.lower().endswith(".dwg"):
                    extract_units_from_upload(filename, b"")
                if not raw_text:
                    raise DomainValidationError("EMPTY_DOCUMENT", "Field 'text' must be non-empty.")
                permit_no = str(body.get("permit_no") or "").strip() or None
                issuing_authority = str(body.get("issuing_authority") or "").strip() or None
                language = str(body.get("language") or "mk").strip().lower()
                source_crs = str(body.get("source_crs") or "").strip() or None
                method_raw = str(body.get("extraction_method_override") or "text_layer")
                method = method_raw if method_raw in {"text_layer", "ocr", "table", "dxf"} else "text_layer"
                try:
                    raw_override = body.get("ocr_confidence_override")
                    if raw_override is not None:
                        conf = float(raw_override)
                        if not (0.0 <= conf <= 1.0):
                            raise DomainValidationError("INVALID_CONFIDENCE", "ocr_confidence_override must be in [0.0, 1.0].")
                        if method == "ocr" and conf >= 0.75:
                            raise DomainValidationError(
                                "OCR_CONFIDENCE_CANNOT_BYPASS_REVIEW",
                                "Client-supplied OCR confidence overrides cannot reach >= 0.75 to bypass mandatory OCR verification.",
                            )
                    else:
                        conf = 0.58 if method == "ocr" else 0.93
                except DomainValidationError:
                    raise
                except (TypeError, ValueError) as exc:
                    raise DomainValidationError("INVALID_CONFIDENCE", f"Invalid ocr_confidence_override: {exc}") from exc
                flags = ["experimental_cad_requires_representative_validation"] if method == "dxf" else []
                units = [ExtractedUnit(locator="page:1", text=raw_text, metadata={"page": 1})]
                raw_coords = body.get("coordinates")
                if raw_coords is None:
                    coords_pair = None
                elif isinstance(raw_coords, list) and len(raw_coords) == 2:
                    try:
                        coords_pair = (float(raw_coords[0]), float(raw_coords[1]))
                    except (TypeError, ValueError) as exc:
                        raise DomainValidationError("INVALID_COORDINATES", f"Non-numeric coordinates: {exc}") from exc
                else:
                    raise DomainValidationError("INVALID_COORDINATES", "coordinates must be a 2-element [x, y] list.")

            parsed = parse_permit_units(
                units=units,
                extraction_method=method,  # type: ignore[arg-type]
                base_confidence=conf,
                base_flags=flags,
                permit_no=permit_no,
                issuing_authority=issuing_authority,
                language=language,
                source_crs=source_crs,
                coordinates=coords_pair,
            )
            with lock:
                return domain_store.upsert_extraction(
                    parsed=parsed,
                    source_filename=filename,
                    actor_sub=actor.sub,
                    actor_name=actor.name,
                    actor_roles=actor.roles,
                )
        except DomainError as exc:
            _raise_http(exc)

    @router.post("/extractions/{extraction_id}/match")
    def match_extraction(extraction_id: str, request: Request) -> dict[str, Any]:
        actor = _staff_actor(request)
        try:
            with lock:
                return domain_store.create_or_refresh_proposal(
                    extraction_id=extraction_id,
                    actor_sub=actor.sub,
                    actor_name=actor.name,
                    actor_roles=actor.roles,
                )
        except DomainError as exc:
            _raise_http(exc)

    @router.get("/proposals")
    def list_proposals(request: Request, status: str | None = None) -> dict[str, Any]:
        _staff_actor(request)
        with lock:
            cad_ver, _ = domain_store.get_cadastre_meta()
            proposals = domain_store.list_proposals(status=status)
        return {"cadastre_version": cad_ver, "proposals": proposals}

    @router.get("/proposals/{proposal_id}")
    def get_proposal(proposal_id: str, request: Request) -> dict[str, Any]:
        _staff_actor(request)
        try:
            with lock:
                return domain_store.get_proposal(proposal_id)
        except DomainError as exc:
            _raise_http(exc)

    @router.post("/proposals/{proposal_id}/decision")
    def decide_proposal(proposal_id: str, req: DecisionRequest, request: Request) -> dict[str, Any]:
        actor = _staff_actor(request)
        try:
            with lock:
                updated, genie_doc = domain_store.decide_proposal(
                    proposal_id=proposal_id,
                    decision=req,
                    actor_sub=actor.sub,
                    actor_name=actor.name,
                    actor_roles=actor.roles,
                )
                if genie_doc is not None:
                    try:
                        genie_store.ingest_chunks(
                            document_id=genie_doc["document_id"],
                            document_name=genie_doc["document_name"],
                            url=f"/v1/documents/{genie_doc['document_id']}/source",
                            graph_name=genie_doc["graph_name"],
                            language=genie_doc["language"],
                            category_labels=genie_doc["category_labels"],
                            service_labels=genie_doc["service_labels"],
                            units=[
                                (
                                    "permit:approved",
                                    genie_doc["english_text"],
                                    genie_doc["original_text"],
                                    genie_doc["metadata"],
                                )
                            ],
                            entities=genie_doc["entities"],
                        )
                        domain_store.set_chat_index_status("proposal", proposal_id, "indexed")
                        updated["chat_index_status"] = "indexed"
                    except Exception as idx_exc:
                        domain_store.set_chat_index_status("proposal", proposal_id, "pending_retry")
                        updated["chat_index_status"] = "pending_retry"
                        domain_store.record_external_audit(
                            actor_sub=actor.sub,
                            actor_name=actor.name,
                            actor_roles=actor.roles,
                            action="chat_index_failed_pending_retry",
                            target_type="proposal",
                            target_id=proposal_id,
                            detail={"error": str(idx_exc)},
                        )
                return updated
        except DomainError as exc:
            _raise_http(exc)

    @router.get("/obligations")
    def list_obligations(
        request: Request,
        municipality_id: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        _staff_actor(request)
        with lock:
            obligations = domain_store.list_obligations(municipality_id=municipality_id, status=status)
            cad_ver, _ = domain_store.get_cadastre_meta()
        return {
            "cadastre_version": cad_ver,
            "anti_greenwashing_notice": (
                "Planned, executed, and overdue obligations are NOT counted as active trees in the official "
                "Green Cadastre until verified on site."
            ),
            "obligations": obligations,
        }

    @router.post("/obligations/{obligation_id}/status")
    def update_obligation_status(
        obligation_id: str,
        req: ObligationStatusUpdateRequest,
        request: Request,
    ) -> dict[str, Any]:
        actor = _staff_actor(request)
        try:
            with lock:
                updated, genie_instr = domain_store.update_obligation_status(
                    obligation_id=obligation_id,
                    req=req,
                    actor_sub=actor.sub,
                    actor_name=actor.name,
                    actor_roles=actor.roles,
                )
                if genie_instr is not None:
                    try:
                        if genie_instr["action"] == "ingest":
                            genie_store.ingest_chunks(
                                document_id=genie_instr["document_id"],
                                document_name=genie_instr["document_name"],
                                url=f"/v1/documents/{genie_instr['document_id']}/source",
                                graph_name=genie_instr["graph_name"],
                                language=genie_instr["language"],
                                category_labels=genie_instr["category_labels"],
                                service_labels=genie_instr["service_labels"],
                                units=[
                                    (
                                        "obligation:verified",
                                        genie_instr["english_text"],
                                        genie_instr["original_text"],
                                        genie_instr["metadata"],
                                    )
                                ],
                                entities=genie_instr["entities"],
                            )
                            domain_store.set_chat_index_status("obligation", obligation_id, "indexed")
                            updated["chat_index_status"] = "indexed"
                        elif genie_instr["action"] == "retract":
                            genie_store.retract_document(genie_instr["document_id"])
                            domain_store.set_chat_index_status("obligation", obligation_id, "retracted")
                            updated["chat_index_status"] = "retracted"
                    except Exception as idx_exc:
                        domain_store.set_chat_index_status("obligation", obligation_id, "pending_retry")
                        updated["chat_index_status"] = "pending_retry"
                        domain_store.record_external_audit(
                            actor_sub=actor.sub,
                            actor_name=actor.name,
                            actor_roles=actor.roles,
                            action="chat_index_failed_pending_retry",
                            target_type="obligation",
                            target_id=obligation_id,
                            detail={"error": str(idx_exc)},
                        )
                return updated
        except DomainError as exc:
            _raise_http(exc)

    @router.get("/obligations/export.geojson")
    def export_obligations_geojson(request: Request) -> Response:
        _staff_actor(request)
        with lock:
            fc = domain_store.export_obligations_geojson()
        body = json.dumps(fc, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        return Response(
            content=body,
            media_type="application/geo+json; charset=utf-8",
            headers={"content-disposition": 'attachment; filename="skopje-compensatory-obligations.geojson"'},
        )

    @router.get("/spatial/near")
    def spatial_near(
        request: Request,
        lon: float = Query(..., description="WGS84 longitude"),
        lat: float = Query(..., description="WGS84 latitude"),
        r: float = Query(500.0, description="Search radius in meters"),
    ) -> dict[str, Any]:
        _staff_actor(request)
        try:
            with lock:
                return domain_store.spatial_near(lon=lon, lat=lat, radius_m=r)
        except DomainError as exc:
            _raise_http(exc)

    @router.get("/cadastre/export.geojson")
    def export_cadastre_geojson(request: Request) -> Response:
        _staff_actor(request)
        with lock:
            fc = domain_store.export_cadastre_geojson()
        # Deterministic JSON encoding guarantees byte-identical responses when Cadastre state has not mutated.
        body = json.dumps(fc, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        return Response(
            content=body,
            media_type="application/geo+json; charset=utf-8",
            headers={"content-disposition": 'attachment; filename="skopje-green-cadastre.geojson"'},
        )

    @router.get("/analytics/cumulative-impact")
    def cumulative_impact(request: Request) -> dict[str, Any]:
        _staff_actor(request)
        with lock:
            return domain_store.cumulative_impact_analytics()

    @router.get("/analytics/priority-greening.geojson")
    def export_priority_greening_geojson(request: Request) -> Response:
        _staff_actor(request)
        with lock:
            fc = domain_store.export_priority_greening_geojson()
        body = json.dumps(fc, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        return Response(
            content=body,
            media_type="application/geo+json; charset=utf-8",
            headers={"content-disposition": 'attachment; filename="skopje-priority-greening.geojson"'},
        )

    @router.get("/audit")
    def get_audit_log(request: Request, limit: int = Query(50, ge=1, le=200)) -> dict[str, Any]:
        _staff_actor(request)
        with lock:
            return {"entries": domain_store.list_audit_log(limit=limit)}

    def _audit_dataprep(actor: AuthenticatedActor, action: str, detail: dict[str, Any]) -> None:
        with lock:
            domain_store.record_external_audit(
                actor_sub=actor.sub,
                actor_name=actor.name,
                actor_roles=actor.roles,
                action=action,
                target_type="dataprep",
                target_id=str(detail.get("document_id") or detail.get("file_id") or "unknown"),
                detail=detail,
            )

    app = create_genie_app(
        city_id="skopje",
        title="Skopje Green Infrastructure AI Assistant (GENIE.AI + OPEA)",
        store=genie_store,
        glossary=glossary,
        domain_router=router,
        system_prompt=SKOPJE_SYSTEM_PROMPT,
        abstention_message=SKOPJE_ABSTENTION_MESSAGE,
        allow_anonymous_chat=False,
        allowed_chat_roles=allowed_roles,
        dataprep_write_roles={"dataprep_admin"},
        reserved_labels={REVIEW_APPROVED_LABEL},
        required_read_labels=required_labels,
        required_graphs=authorized_graphs,
        exclude_legacy=True,
        dataprep_audit_hook=_audit_dataprep,
        allowed_languages=allowed_languages,
        auth_mode=auth_mode,
    )
    app.state.domain_store = domain_store
    app.state.manifest = manifest
    return app


app = build_app()
