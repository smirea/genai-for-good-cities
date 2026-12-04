# Skopje Green Infrastructure AI Assistant

Internal municipal staff workspace for PE Parks and Greenery (`ЈП Паркови и зеленило`) and the City of Skopje (`Град Скопје` / `Qyteti i Shkupit`), built on the Apache 2.0 ITU GENIE.AI and OPEA stack for the IEEE HT x UNDP GenAI for Good Challenge: Cities Edition.

## Scope and governance boundaries

- **Access mode (`PROVEN`):** Strictly internal (`access_mode: "staff_only"` in `projects/skopje/city.manifest.json`). Version 1 exposes no public-facing portal. Residents such as Vesna benefit indirectly through accurate canopy tracking and timely compensatory planting follow-up.
- **Anti-greenwashing rule (`PROVEN`):** Planned compensatory plantings never enter the official Green Cadastre as live trees. They live in a separate Obligations Register (`planned`, `executed`, `verified`, `overdue`) and enter official Cadastre GeoJSON exports only after field verification by an authorized approver.
- **Reviewed-document chat gate (`PROVEN`):** The manifest enforces `okf.required_chat_labels: ["review_status_approved"]`, and the backend enforces `AND` label filtering plus direct `/v1/chatqna` injection so unreviewed permits never appear in chat answers.
- **Human-in-the-loop only (`PROVEN`):** Approval commits Green Cadastre and Obligations Register updates only. The system never issues permitting or enforcement determinations.
- **Configurable approver role (`PHASE2_DATA`):** `city.manifest.json` stores `approver_roles: ["cadastre_approver"]` so the City of Skopje can confirm the exact signing authority during Phase 2 without code changes.
- **PII redaction (`PROVEN`):** Permit extraction strips private individual investor names, 13-digit EMBG national IDs, emails, phones, and private investor addresses before storage or GENIE.AI indexing.
- **CAD license boundary (`PROVEN`):** Proprietary `.dwg` files return HTTP 415 because LibreDWG is GPL-3.0 (disallowed under Challenge Official Rules Section 9) and ODA is proprietary. Open `.dxf` extraction runs via MIT `ezdxf` and flags every result `experimental_cad_requires_representative_validation`.

## Languages and domain glossary

The portal and `EntityGlossary` (`projects/skopje/backend/domain.py`) support Macedonian (`mk`, primary default), Albanian (`sq`, co-official first-class), and English (`en`, technical terminology).

- All 10 constituent municipalities of the City of Skopje resolve across Macedonian Cyrillic, Macedonian Latin, and Albanian (`Центар`/`Centar`/`Qendër`, `Карпош`/`Karpoš`/`Karposh`, `Аеродром`/`Aerodrom`, `Кисела Вода`/`Kisela Voda`/`Kisella Vodë`, `Чаир`/`Čair`/`Çair`, `Гази Баба`/`Gazi Baba`/`Gazi Babë`, `Бутел`/`Butel`, `Ѓорче Петров`/`Gjorče Petrov`/`Gjorçe Petrov`, `Сарај`/`Saraj`, `Шуто Оризари`/`Šuto Orizari`/`Shuto Orizarë`).
- Botanical genus discipline keeps generic vernacular terms at genus rank (`липа` maps to `Tilia spp.`, `платан` and `rrapi` map to `Platanus spp.`, while `чинар` maps to `Platanus orientalis`).
- Trunk circumference (`обем на стебло`) converts deterministically to diameter at breast height using `DBH = circumference / pi`.
- Coordinate reference systems (`EPSG:6316`, `EPSG:32634`, `EPSG:4326`) are read dynamically from source metadata via MIT `pyproj`, recording transformation pipeline and uncertainty meters.

## Local ports and commands

| Service | Port | Command |
| --- | --- | --- |
| OPEA FastAPI + Skopje domain router | `8103` | `GENIE_AUTH_MODE=dev uv run uvicorn projects.skopje.backend.app:app --host 127.0.0.1 --port 8103` |
| Shared Bun BFF | `3103` | `GENIE_AUTH_MODE=dev bun packages/genie-bff/src/cli.ts --manifest projects/skopje/city.manifest.json` |
| Vue 3 staff portal (Vite) | `5103` | `bun run --cwd projects/skopje/frontend dev` |

## Verification commands

Run these checks from the repository root:

```bash
uv run ruff check projects/skopje
uv run pytest projects/skopje/backend/test_skopje.py -v
bun run --cwd projects/skopje/frontend build
bunx oxlint projects/skopje/frontend/src
```

## Synthetic data notice (`BUILT_SYNTHETIC`)

The seeded Green Cadastre trees (`SKP-TREE-0001` through `SKP-TREE-0024`), green zones (`SKP-ZONE-01` through `SKP-ZONE-06`), cadastral parcels (including the collision test pair `КО Карпош 1 / КП 1234/1` and `КО Центар 1 / КП 1234/1`), obligations, and 10-municipality Urban Heat Island and Biotope layers are synthetic demonstration fixtures. Tree ID prefixes, CRS definitions, and GIS layers will be replaced by live municipal exports during Phase 2.

## Submission dossier

All six IEEE HT x UNDP dossier files live in `projects/skopje/submission/`:

- `narrative-proposal.md`
- `responsible-ai-ethics.md`
- `genie-ai-integration.md`
- `pilot-and-budget-plan.md`
- `pitch-deck.md`
- `submission-checklist.md`

Before linking a public repository in the IEEE Funding Portal, export a standalone single-city repository (Official Rules Section 7 permits submitting one city only):

```bash
bun scripts/export-city.ts skopje
```

## License

Licensed under the Apache License, Version 2.0. All Python, TypeScript, Vue, container, and default model dependencies use OSI-approved permissive licenses.
