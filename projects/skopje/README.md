# Skopje Green Infrastructure AI Assistant

Internal municipal staff workspace for PE Parks and Greenery (`ЈП Паркови и зеленило`) and the City of Skopje (`Град Скопје` / `Qyteti i Shkupit`), built on a wire-compatible Apache 2.0 ITU GENIE.AI and OPEA overlay profile for the IEEE HT x UNDP GenAI for Good Challenge: Cities Edition.

## Scope and governance boundaries

- **Access mode (`PROVEN`):** Strictly internal (`access_mode: "staff_only"` in `projects/skopje/city.manifest.json`). Version 1 exposes no public-facing portal. Residents such as Vesna benefit indirectly through accurate canopy tracking and timely compensatory planting follow-up.
- **Anti-greenwashing rule & partial-overdue accountability (`PROVEN`):** Planned compensatory plantings never enter the official Green Cadastre as live trees. They live in a separate Obligations Register (`planned`, `executed`, `verified`, `overdue`) and enter official Cadastre GeoJSON exports only after field verification by an authorized approver. Partially verified past-due obligations report `effective_status: "overdue"` and count the remaining shortfall in `overdue_obligation_trees`.
- **Reviewed-document chat gate & transactional outbox (`PROVEN`):** The manifest enforces `okf.required_chat_labels: ["review_status_approved"]`, and the backend enforces `AND` label filtering plus direct `/v1/chatqna` injection so unreviewed permits never appear in chat answers. Approvals, verifications, and retractions persist through a transactional `skopje_index_outbox` (`POST /admin/reconcile-outbox`, surfacing `chat_index_status`) paired with `masked_document_ids_provider` so reverted documents stay masked from chat even during a store outage.
- **Human-in-the-loop only (`PROVEN`):** Approval commits Green Cadastre and Obligations Register updates only. The system never issues permitting or enforcement determinations.
- **Configurable approver role (`PHASE2_DATA`):** `city.manifest.json` stores `approver_roles: ["cadastre_approver"]` so the City of Skopje can confirm the exact signing authority during Phase 2 without code changes.
- **Fail-closed investor PII redaction (`PROVEN`):** Permit extraction strips private individual investor/applicant names across Macedonian (`Инвеститор`, `Барателот`, `Странката`), Albanian (`Investitor`, `Kërkuesi`, `Pala`), and unlabeled personal name pairs (guarded by a municipal/street/botanical allowlist), plus 13-digit EMBG national IDs, emails, phones, and private investor addresses before storage or GENIE.AI indexing.
- **CAD & OCR license boundary (`PROVEN`):** Proprietary `.dwg` files return HTTP 415 because LibreDWG is GPL-3.0 (disallowed under Challenge Official Rules Section 9) and ODA is proprietary. Open `.dxf` extraction runs via MIT `ezdxf` and flags every result `experimental_cad_requires_representative_validation`. PDF rasterization for optional Apache 2.0 Tesseract OCR uses Apache-2.0/BSD-3-Clause `pypdfium2` (zero GPL dependencies).

## Languages and domain glossary

The portal and `EntityGlossary` (`projects/skopje/backend/domain.py`) support English (`en`, default UI language), Macedonian (`mk`, co-official), and Albanian (`sq`, co-official first-class).

## Visual overview

![Skopje Sovereign GENIE.AI + OPEA Architecture](submission/assets/architecture-genie-dag.svg)

![Skopje Anti-Greenwashing & Human Approval Workflow](submission/assets/anti-greenwashing-workflow.svg)

- All 10 constituent municipalities of the City of Skopje resolve across Macedonian Cyrillic, Macedonian Latin, and Albanian (`Центар`/`Centar`/`Qendër`, `Карпош`/`Karpoš`/`Karposh`, `Аеродром`/`Aerodrom`, `Кисела Вода`/`Kisela Voda`/`Kisella Vodë`, `Чаир`/`Čair`/`Çair`, `Гази Баба`/`Gazi Baba`/`Gazi Babë`, `Бутел`/`Butel`, `Ѓорче Петров`/`Gjorče Petrov`/`Gjorçe Petrov`, `Сарај`/`Saraj`, `Шуто Оризари`/`Šuto Orizari`/`Shuto Orizarë`), with Roman-numeral KO normalization (`Карпош I` -> `karpos 1`).
- Botanical discipline keeps generic vernacular terms at genus rank (`липа` -> `Tilia spp.`, `платан`/`rrapi` -> `Platanus spp.`, `топола` -> `Populus spp.`), preserves explicit Latin binomials (`Tilia cordata` stays species; `чинар` -> `Platanus orientalis`), and flags ambiguous bare `костен` (`Aesculus` vs `Castanea`).
- Trunk circumference (`обем на стебло`) converts deterministically to diameter at breast height using `DBH = circumference / pi` (with implausible values `> 350 cm` flagged for review).
- Coordinate reference systems (`EPSG:6316`, `EPSG:32634`, `EPSG:4326`) are read dynamically via MIT `pyproj`; `/spatial/near` measures `EPSG:32634` projected polygon-edge distances (including interior holes); three separate QGIS RFC 7946 GeoJSON layers export Cadastre (`/cadastre/export.geojson`), Obligations (`/obligations/export.geojson`), and Priority Greening (`/analytics/priority-greening.geojson`).

## Local ports and commands

Start all three local processes with one command from the repository root (`bun run skopje` sets `GENIE_AUTH_MODE=dev` and automatically opens `http://127.0.0.1:5103` once ready; pass `--no-open` to skip opening the browser):

```bash
bun run skopje            # Auto-opens http://127.0.0.1:5103 (EN default | MK | SQ)
bun run skopje --no-open  # Start stack without opening a browser tab
```

Or run each service explicitly in separate terminals:

| Service | Port | Command |
| --- | --- | --- |
| OPEA FastAPI + Skopje domain router | `8103` | `GENIE_AUTH_MODE=dev uv run uvicorn projects.skopje.backend.app:app --host 127.0.0.1 --port 8103` |
| Shared Bun BFF | `3103` | `GENIE_AUTH_MODE=dev bun packages/genie-bff/src/cli.ts --manifest projects/skopje/city.manifest.json` |
| Vue 3 staff portal (Vite) | `5103` | `bun run --cwd projects/skopje/frontend dev` |

## Verification commands

Run these checks from the repository root:

```bash
uv run ruff check projects/skopje
GENIE_AUTH_MODE=dev uv run pytest projects/skopje/backend/test_skopje.py -v
bun run --cwd projects/skopje/frontend build
bunx oxlint projects/skopje/frontend/src
```

## Synthetic data notice (`BUILT_SYNTHETIC`)

The seeded Green Cadastre trees (`SKP-TREE-0001` through `SKP-TREE-0024`), green zones (`SKP-ZONE-01` through `SKP-ZONE-06`), cadastral parcels (including the collision test pair `КО Карпош 1 / КП 1234/1` and `КО Центар 1 / КП 1234/1`), obligations, and 10-municipality Urban Heat Island and Biotope layers are synthetic demonstration fixtures. Tree ID prefixes, CRS definitions, and GIS layers will be replaced by live municipal exports during Phase 2.

## Submission dossier & pitch deck

All six IEEE HT x UNDP dossier files and 12-slide presentation assets live in `projects/skopje/submission/`:

- **12-Slide Presentation:** [Interactive HTML Deck](submission/presentation.html) · [Pure-Vector 16:9 PDF](submission/presentation.pdf)
- [Narrative proposal](submission/narrative-proposal.md)
- [Responsible AI and ethics framework](submission/responsible-ai-ethics.md)
- [GENIE.AI and OPEA integration architecture](submission/genie-ai-integration.md)
- [Pilot and budget plan](submission/pilot-and-budget-plan.md)
- [Phase 3 pitch deck and 3-minute live demo script](submission/pitch-deck.md)
- [Submission checklist](submission/submission-checklist.md)

Before publishing or linking a repository in the IEEE Funding Portal, export a standalone single-city repository (which omits `packages/zindi-assessment` by default to comply with Zindi private code-sharing rules) and keep it private until written organizer confirmation under Official Rules Section 16:

```bash
bun scripts/export-city.ts skopje --out exports/skopje
```

## License

Licensed under the Apache License, Version 2.0. All Python, TypeScript, Vue, container, and default model dependencies use OSI-approved permissive licenses.
