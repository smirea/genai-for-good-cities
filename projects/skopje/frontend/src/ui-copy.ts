// SPDX-License-Identifier: Apache-2.0
import type { ChatLabels } from "@genai-cities/genie-ui";
import type { SkopjeLang } from "./locales.ts";

type Dict = Record<string, string>;

export interface UiCopy {
  brand: string;
  brandSub: string;
  crumbRoot: string;
  nav: { review: string; spatial: string; obligations: string; impact: string };
  navShort: { review: string; spatial: string; obligations: string; impact: string };
  navLabel: string;
  menu: string;
  closeNav: string;
  skip: string;
  language: string;
  portalTag: string;
  noticeLabel: string;
  more: string;
  less: string;
  close: string;
  session: string;
  devRole: string;
  roleShort: Record<string, string>;
  oidcToggle: string;
  signedOut: string;
  cadastreStats: string;
  trees: string;
  zones: string;
  pending: string;
  exportBtn: string;
  exportTitle: string;
  exportSub: string;
  layers: Record<"cadastre" | "obligations" | "priority", { title: string; sub: string }>;
  auditBtn: string;
  auditSub: string;
  auditEmpty: string;
  outboxTitle: string;
  outboxBody: string;
  reconcile: string;
  reconciled: string;

  reviewTitle: string;
  reviewDesc: string;
  intakeTitle: string;
  intakeSub: string;
  samplesLabel: string;
  samples: Record<"ambiguous" | "albanian" | "ocr" | "dxf" | "dwg", string>;
  dropTitle: string;
  dropSub: string;
  clearFile: string;
  extracting: string;
  queueTitle: string;
  queueSub: string;
  statusLabels: Dict;
  flagLabels: Dict;
  noFlags: string;
  confidence: string;
  inspectorEmptyTitle: string;
  inspectorEmptyBody: string;
  parcel: string;
  municipality: string;
  method: string;
  committedAs: string;
  piiBadge: string;
  splitTitle: string;
  splitSub: string;
  cadastreCol: string;
  cadastreColSub: string;
  obligationCol: string;
  obligationColSub: string;
  removeTree: string;
  plantObligation: string;
  due: string;
  noDue: string;
  dbh: string;
  circumference: string;
  willBePlanned: string;
  flagsTitle: string;
  candidatesTitle: string;
  candidatesHint: string;
  sourceTitle: string;
  provenanceTitle: string;
  needsCheck: string;
  decisionTitle: string;
  decisionSub: string;
  reviewerNotApprover: string;
  plannerReadOnly: string;
  errTitles: Dict;
  errHints: Dict;
  refreshQueue: string;
  rematch: string;
  decisionDone: Record<"edit" | "approve" | "reject", string>;
  matched: string;
  closedTitle: string;
  closedBody: string;
  backToQueue: string;

  spatialTitle: string;
  spatialDesc: string;
  presetsLabel: string;
  radius: string;
  coordinates: string;
  mapHint: string;
  mapAria: string;
  legend: Record<"active" | "removed" | "zone" | "obligation" | "counted" | "radius", string>;
  resultsTitle: string;
  resultsEmpty: string;
  treesNear: string;
  zonesNear: string;
  oblNear: string;
  inside: string;
  removed: string;
  chatSub: string;
  zoomCity: string;
  zoomSite: string;
  zoomLabel: string;

  oblTitle: string;
  oblDesc: string;
  excludedTrees: string;
  verifiedOf: string;
  dueIn: string;
  overdueBy: string;
  treesVerifiedLabel: string;
  oblEmpty: string;
  chatIndex: string;
  oblExecutedShort: string;
  oblVerifiedShort: string;
  oblReadOnly: string;
  oblVerifyRole: string;

  impactTitle: string;
  impactDesc: string;
  rankTitle: string;
  rankSub: string;
  scatterTitle: string;
  scatterSub: string;
  xAxis: string;
  yAxis: string;
  hotBare: string;
  impervious: string;
  activeTrees: string;
  removedTrees: string;
  unfulfilled: string;
  overdueTrees: string;
  verifiedReplacement: string;
  priority: string;
  flagsWhy: string;
  reasonLabels: Dict;
  tierLabels: Dict;
  focusOnMap: string;

  toastSignedIn: string;
  toastExported: string;
  toastObligation: string;
  chatExtra: Partial<ChatLabels>;
}

export const UI_COPY: Record<SkopjeLang, UiCopy> = {
  en: {
    brand: "Green Cadastre Desk",
    brandSub: "Skopje · PE Parks and Greenery",
    crumbRoot: "City of Skopje",
    nav: { review: "Permit Review", spatial: "Spatial & Chat", obligations: "Obligations", impact: "Heat & Canopy" },
    navShort: { review: "Review", spatial: "Map", obligations: "Obligations", impact: "Impact" },
    navLabel: "Workspace",
    menu: "Open navigation",
    closeNav: "Close navigation",
    skip: "Skip to content",
    language: "Language",
    portalTag: "INTERNAL STAFF PORTAL · V1",
    noticeLabel: "Staff only",
    more: "More",
    less: "Less",
    close: "Close",
    session: "Session",
    devRole: "Dev role",
    roleShort: { cadastre_approver: "Approver", cadastre_reviewer: "Reviewer", gis_planner: "GIS" },
    oidcToggle: "Production OIDC sign-in",
    signedOut: "Not signed in",
    cadastreStats: "Official cadastre",
    trees: "trees",
    zones: "zones",
    pending: "pending review",
    exportBtn: "Export",
    exportTitle: "GeoJSON layers",
    exportSub: "RFC 7946 · EPSG:4326 · versioned",
    layers: {
      cadastre: { title: "Official Green Cadastre", sub: "Approved trees and green zones only" },
      obligations: { title: "Obligations Register", sub: "Compensatory planting, kept outside the cadastre" },
      priority: { title: "Priority greening", sub: "10 municipalities · synthetic_demo_layers" },
    },
    auditBtn: "Audit",
    auditSub: "Append-only · newest first",
    auditEmpty: "No audit events yet.",
    outboxTitle: "Chat index outbox has records waiting",
    outboxBody: "Some approved records have not reached the grounded chat index yet. Reconcile to retry them.",
    reconcile: "Reconcile now",
    reconciled: "Chat index reconciled: {processed}/{total} succeeded, {pending} pending.",

    reviewTitle: "Permit review",
    reviewDesc: "Extract removal permits, DUP excerpts, and site plans, then approve exactly what enters the official Green Cadastre. Planned replacement trees go to the Obligations Register.",
    intakeTitle: "New document",
    intakeSub: "Investor names and EMBG numbers are redacted before storage",
    samplesLabel: "Synthetic samples",
    samples: { ambiguous: "Ambiguous KP", albanian: "Albanian permit", ocr: "Low-OCR scan", dxf: "DXF site plan", dwg: "DWG → 415" },
    dropTitle: "Drop a permit file, or browse",
    dropSub: ".pdf · .docx · .xlsx · .dxf · .csv · .geojson · .txt",
    clearFile: "Remove file",
    extracting: "Extracting…",
    queueTitle: "Proposal queue",
    queueSub: "{pending} awaiting review · {total} total",
    statusLabels: { pending_review: "Pending review", approved: "Approved", rejected: "Rejected" },
    flagLabels: {
      ambiguous_parcel: "Ambiguous parcel",
      unmatched_parcel: "Unmatched parcel",
      missing_parcel_identifier: "Missing parcel ID",
      low_confidence_ocr: "Low-confidence OCR",
      pii_manual_review_required: "PII needs review",
      undeclared_crs_requires_verification: "Undeclared CRS",
      implausible_dbh_requires_review: "Implausible DBH",
      ambiguous_botanical_taxon_requires_review: "Ambiguous taxon",
      species_mismatch_requires_review: "Species mismatch",
      refused_permit_no_cadastre_removal: "Refused permit",
      removal_permit_zero_removals_extracted: "No removals found",
      no_structured_items_extracted_manual_review_required: "Nothing extracted",
      experimental_cad_requires_representative_validation: "Experimental CAD parse",
      ocr_missing_mkd_sqi_traineddata: "OCR language pack missing",
      ocr_unavailable_manual_entry_required: "OCR unavailable",
      ocr_failed_manual_entry_required: "OCR failed",
      ocr_empty_manual_entry_required: "OCR found no text",
    },
    noFlags: "No blocking flags. Ready for an approver.",
    confidence: "confidence",
    inspectorEmptyTitle: "Select a proposal",
    inspectorEmptyBody: "Pick a proposal from the queue, or extract a new document, to compare the cadastre and obligation changes side by side.",
    parcel: "Parcel",
    municipality: "Municipality",
    method: "Method",
    committedAs: "Committed as cadastre v{v}",
    piiBadge: "PII redacted · {n}",
    splitTitle: "Anti-greenwashing split",
    splitSub: "Only executed facts change the official cadastre. Promised plantings stay in the Obligations Register until field-verified.",
    cadastreCol: "Official Green Cadastre",
    cadastreColSub: "Executed facts only",
    obligationCol: "Obligations Register",
    obligationColSub: "Excluded until field-verified",
    removeTree: "Remove tree",
    plantObligation: "Planting obligation",
    due: "due",
    noDue: "no due date",
    dbh: "DBH",
    circumference: "circ.",
    willBePlanned: "status → planned",
    flagsTitle: "Approval gates",
    candidatesTitle: "Candidate parcels",
    candidatesHint: "Pick the exact cadastral municipality (KO) for this KP.",
    sourceTitle: "Redacted source",
    provenanceTitle: "Field provenance",
    needsCheck: "check",
    decisionTitle: "Decision",
    decisionSub: "expected_cadastre_version {v}",
    reviewerNotApprover: "Reviewers can save edits. Approval needs the cadastre_approver role (the server answers 403).",
    plannerReadOnly: "GIS planners have read-only access to the review queue.",
    errTitles: {
      "403": "Not authorised · HTTP 403",
      "409": "Cadastre moved on · HTTP 409",
      "415": "Unsupported format · HTTP 415",
      "422": "Approval gate still open · HTTP 422",
      generic: "Request failed",
    },
    errHints: {
      "403": "Switch to the Approver role, or ask an authorised approver to commit this proposal.",
      "409": "Someone committed a newer cadastre version. Re-match this proposal against it, check the result, then approve.",
      "415": "Proprietary DWG is blocked (GPL / proprietary readers). Export the drawing to DXF or GeoJSON.",
      "422": "Resolve the flagged fields (KO, OCR, PII), save the edit, and then approve.",
      generic: "",
    },
    refreshQueue: "Refresh queue",
    rematch: "Refresh & re-match",
    decisionDone: { edit: "Edits saved and re-matched", approve: "Approved and committed to the cadastre", reject: "Proposal rejected" },
    matched: "Matched {permit} → {id}",
    closedTitle: "Decision recorded",
    closedBody: "This proposal is closed. Its effects are in the audit log.",
    backToQueue: "Queue",

    spatialTitle: "Spatial lookup & grounded chat",
    spatialDesc: "Metric radius queries in EPSG:32634 against the official cadastre, green zones, and planting obligations. Chat answers use approved records only.",
    presetsLabel: "Sites",
    radius: "Radius",
    coordinates: "Point (WGS84)",
    mapHint: "Click anywhere on the map to query that point",
    mapAria: "Skopje Green Cadastre map: trees, green zones, and planting obligations",
    legend: {
      active: "Active tree",
      removed: "Removed",
      zone: "Green zone",
      obligation: "Obligation (not in cadastre)",
      counted: "Obligation (verified)",
      radius: "Query radius",
    },
    resultsTitle: "Within radius",
    resultsEmpty: "Nothing within this radius.",
    treesNear: "Cadastre trees",
    zonesNear: "Green zones",
    oblNear: "Planting obligations",
    inside: "inside",
    removed: "removed",
    chatSub: "Approved corpus only · review_status_approved",
    zoomCity: "City",
    zoomSite: "Site",
    zoomLabel: "Map zoom",

    oblTitle: "Planting obligations",
    oblDesc: "Compensatory planting promised by permits. These trees never count in the official cadastre until an approver verifies them in the field.",
    excludedTrees: "Trees excluded",
    verifiedOf: "{v} of {r} verified",
    dueIn: "due in {d} d",
    overdueBy: "{d} d overdue",
    treesVerifiedLabel: "Trees verified",
    oblEmpty: "No obligations match this filter.",
    chatIndex: "Chat index",
    oblExecutedShort: "Executed",
    oblVerifiedShort: "Verified",
    oblReadOnly: "GIS planners have read-only access to obligations.",
    oblVerifyRole: "Reviewers can mark plantings executed. Verifying them into the cadastre needs cadastre_approver.",

    impactTitle: "Heat island & canopy",
    impactDesc: "Ten municipalities ranked by greening priority: urban heat, canopy cover, canopy loss, and overdue obligations.",
    rankTitle: "Priority ranking",
    rankSub: "UHI Δ °C · canopy %",
    scatterTitle: "Heat vs. canopy",
    scatterSub: "Bottom-right is healthy; top-left is hot and bare",
    xAxis: "Biotope canopy (%)",
    yAxis: "UHI Δ (°C)",
    hotBare: "Hot & bare",
    impervious: "Impervious surface",
    activeTrees: "Active trees",
    removedTrees: "Removed trees",
    unfulfilled: "Unfulfilled obligation trees",
    overdueTrees: "Overdue trees",
    verifiedReplacement: "Verified replacements",
    priority: "Priority",
    flagsWhy: "Why it ranks here",
    reasonLabels: {
      elevated_urban_heat_island: "Elevated heat island",
      low_biotope_canopy: "Low canopy",
      overdue_compensatory_obligations: "Overdue obligations",
      uncompensated_canopy_loss: "Uncompensated canopy loss",
    },
    tierLabels: { critical: "Critical", high: "High", medium: "Medium", moderate: "Moderate", low: "Low" },
    focusOnMap: "Open on map",

    toastSignedIn: "Signed in as {name}",
    toastExported: "Exported {layer} · cadastre v{v}",
    toastObligation: "{id} → {status}",
    chatExtra: {
      sources: "Sources",
      evidence: "Evidence",
      evidenceEmpty: "Cited records appear here. Select a citation to read the source.",
      newChat: "New conversation",
      composerHint: "Enter to send · Shift+Enter for a new line",
      readerBoth: "Both",
      loadingSource: "Loading source…",
      citedPassage: "Cited passage",
      emptyTitle: "Ask about approved trees, species, or obligations",
      streaming: "Writing…",
    },
  },
  mk: {
    brand: "Деск за Зелен катастар",
    brandSub: "Скопје · ЈП Паркови и зеленило",
    crumbRoot: "Град Скопје",
    nav: { review: "Ревизија на дозволи", spatial: "Простор и чат", obligations: "Обврски", impact: "Топлина и крошни" },
    navShort: { review: "Ревизија", spatial: "Мапа", obligations: "Обврски", impact: "Ефект" },
    navLabel: "Работен простор",
    menu: "Отвори навигација",
    closeNav: "Затвори навигација",
    skip: "Прескокни до содржина",
    language: "Јазик",
    portalTag: "INTERNAL STAFF PORTAL · V1",
    noticeLabel: "Само за персонал",
    more: "Повеќе",
    less: "Помалку",
    close: "Затвори",
    session: "Сесија",
    devRole: "Dev улога",
    roleShort: { cadastre_approver: "Одобрувач", cadastre_reviewer: "Ревизор", gis_planner: "ГИС" },
    oidcToggle: "Продукциска OIDC пријава",
    signedOut: "Не сте пријавени",
    cadastreStats: "Официјален катастар",
    trees: "дрвја",
    zones: "зони",
    pending: "чекаат ревизија",
    exportBtn: "Извоз",
    exportTitle: "GeoJSON слоеви",
    exportSub: "RFC 7946 · EPSG:4326 · со верзија",
    layers: {
      cadastre: { title: "Официјален Зелен катастар", sub: "Само одобрени дрвја и зелени зони" },
      obligations: { title: "Регистар на обврски", sub: "Заменско садење, надвор од катастарот" },
      priority: { title: "Приоритетно озеленување", sub: "10 општини · synthetic_demo_layers" },
    },
    auditBtn: "Ревизија",
    auditSub: "Само додавање · најнови прво",
    auditEmpty: "Сè уште нема настани.",
    outboxTitle: "Излезниот ред на чат-индексот чека",
    outboxBody: "Некои одобрени записи сè уште не се во чат-индексот. Синхронизирајте за повторен обид.",
    reconcile: "Синхронизирај",
    reconciled: "Чат-индексот е синхронизиран: {processed}/{total} успешни, {pending} чекаат.",

    reviewTitle: "Ревизија на дозволи",
    reviewDesc: "Екстрахирајте одобренија за сеча, извадоци од ДУП и ситуации, па одобрете точно што влегува во официјалниот Зелен катастар. Планираните заменски дрвја одат во Регистарот на обврски.",
    intakeTitle: "Нов документ",
    intakeSub: "Имињата на инвеститорите и ЕМБГ се анонимизираат пред складирање",
    samplesLabel: "Синтетички примери",
    samples: { ambiguous: "Двосмислена КП", albanian: "Албанско одобрение", ocr: "Слаб OCR", dxf: "DXF ситуација", dwg: "DWG → 415" },
    dropTitle: "Пуштете датотека или прелистајте",
    dropSub: ".pdf · .docx · .xlsx · .dxf · .csv · .geojson · .txt",
    clearFile: "Отстрани датотека",
    extracting: "Екстракција…",
    queueTitle: "Ред на предлози",
    queueSub: "{pending} чекаат ревизија · вкупно {total}",
    statusLabels: { pending_review: "Чека ревизија", approved: "Одобрено", rejected: "Одбиено" },
    flagLabels: {
      ambiguous_parcel: "Двосмислена парцела",
      unmatched_parcel: "Несовпадната парцела",
      missing_parcel_identifier: "Недостасува КП",
      low_confidence_ocr: "Слаба OCR доверба",
      pii_manual_review_required: "Лични податоци за проверка",
      undeclared_crs_requires_verification: "Непријавен CRS",
      implausible_dbh_requires_review: "Неверодостоен DBH",
      ambiguous_botanical_taxon_requires_review: "Двосмислен таксон",
      species_mismatch_requires_review: "Несовпаѓање на вид",
      refused_permit_no_cadastre_removal: "Одбиено одобрение",
      removal_permit_zero_removals_extracted: "Нема отстранувања",
      no_structured_items_extracted_manual_review_required: "Ништо не е екстрахирано",
      experimental_cad_requires_representative_validation: "Експериментално CAD читање",
      ocr_missing_mkd_sqi_traineddata: "Недостасува OCR јазичен пакет",
      ocr_unavailable_manual_entry_required: "OCR е недостапен",
      ocr_failed_manual_entry_required: "OCR не успеа",
      ocr_empty_manual_entry_required: "OCR не најде текст",
    },
    noFlags: "Нема блокирачки ознаки. Подготвено за одобрувач.",
    confidence: "доверба",
    inspectorEmptyTitle: "Изберете предлог",
    inspectorEmptyBody: "Изберете предлог од редот или екстрахирајте нов документ за да ги споредите измените во катастарот и обврските.",
    parcel: "Парцела",
    municipality: "Општина",
    method: "Метод",
    committedAs: "Запишано како катастар v{v}",
    piiBadge: "Анонимизирано · {n}",
    splitTitle: "Поделба против greenwashing",
    splitSub: "Само извршени факти го менуваат официјалниот катастар. Ветените садници остануваат во Регистарот на обврски до теренска верификација.",
    cadastreCol: "Официјален Зелен катастар",
    cadastreColSub: "Само извршени факти",
    obligationCol: "Регистар на обврски",
    obligationColSub: "Исклучено до теренска верификација",
    removeTree: "Отстранување дрво",
    plantObligation: "Обврска за садење",
    due: "рок",
    noDue: "без рок",
    dbh: "DBH",
    circumference: "обем",
    willBePlanned: "статус → планирано",
    flagsTitle: "Услови за одобрување",
    candidatesTitle: "Кандидат парцели",
    candidatesHint: "Изберете ја точната катастарска општина (КО) за оваа КП.",
    sourceTitle: "Анонимизиран извор",
    provenanceTitle: "Потекло на полињата",
    needsCheck: "провери",
    decisionTitle: "Одлука",
    decisionSub: "expected_cadastre_version {v}",
    reviewerNotApprover: "Ревизорите можат да зачуваат измени. Одобрувањето бара улога cadastre_approver (серверот враќа 403).",
    plannerReadOnly: "ГИС планерите имаат пристап само за читање.",
    errTitles: {
      "403": "Нема овластување · HTTP 403",
      "409": "Катастарот е променет · HTTP 409",
      "415": "Неподдржан формат · HTTP 415",
      "422": "Отворен услов за одобрување · HTTP 422",
      generic: "Барањето не успеа",
    },
    errHints: {
      "403": "Префрлете се на улогата Одобрувач или побарајте од овластен одобрувач.",
      "409": "Некој запиша понова верзија на катастарот. Повторно споредете го предлогот, проверете го резултатот, па одобрете.",
      "415": "DWG е блокиран (GPL / комерцијални читачи). Извезете во DXF или GeoJSON.",
      "422": "Решете ги означените полиња (КО, OCR, лични податоци), зачувајте, па одобрете.",
      generic: "",
    },
    refreshQueue: "Освежи ред",
    rematch: "Освежи и повторно спореди",
    decisionDone: { edit: "Измените се зачувани и повторно споредени", approve: "Одобрено и запишано во катастарот", reject: "Предлогот е одбиен" },
    matched: "Споредено {permit} → {id}",
    closedTitle: "Одлуката е евидентирана",
    closedBody: "Овој предлог е затворен. Ефектите се во ревизискиот дневник.",
    backToQueue: "Ред",

    spatialTitle: "Просторно пребарување и чат",
    spatialDesc: "Метрички радиус во EPSG:32634 врз официјалниот катастар, зелените зони и обврските. Чатот користи само одобрени записи.",
    presetsLabel: "Локации",
    radius: "Радиус",
    coordinates: "Точка (WGS84)",
    mapHint: "Кликнете на мапата за пребарување на таа точка",
    mapAria: "Мапа на Зелениот катастар на Скопје: дрвја, зелени зони и обврски",
    legend: {
      active: "Активно дрво",
      removed: "Отстрането",
      zone: "Зелена зона",
      obligation: "Обврска (надвор од катастар)",
      counted: "Обврска (верификувана)",
      radius: "Радиус",
    },
    resultsTitle: "Во радиусот",
    resultsEmpty: "Ништо во овој радиус.",
    treesNear: "Дрвја од катастар",
    zonesNear: "Зелени зони",
    oblNear: "Обврски за садење",
    inside: "внатре",
    removed: "отстрането",
    chatSub: "Само одобрен корпус · review_status_approved",
    zoomCity: "Град",
    zoomSite: "Локација",
    zoomLabel: "Зум на мапата",

    oblTitle: "Обврски за садење",
    oblDesc: "Заменско садење ветено со дозволи. Овие дрвја не се бројат во официјалниот катастар додека одобрувач не ги верификува на терен.",
    excludedTrees: "Исклучени дрвја",
    verifiedOf: "{v} од {r} верификувани",
    dueIn: "рок за {d} д",
    overdueBy: "{d} д задоцнето",
    treesVerifiedLabel: "Верификувани дрвја",
    oblEmpty: "Нема обврски за овој филтер.",
    chatIndex: "Чат индекс",
    oblExecutedShort: "Извршени",
    oblVerifiedShort: "Верификувани",
    oblReadOnly: "ГИС планерите имаат само право на читање на обврските.",
    oblVerifyRole: "Ревизорите можат да означат садење како извршено. Верификација во катастарот бара cadastre_approver.",

    impactTitle: "Топлински острови и крошни",
    impactDesc: "Десет општини рангирани по приоритет за озеленување: топлина, покриеност со крошни, загуба и задоцнети обврски.",
    rankTitle: "Рангирање по приоритет",
    rankSub: "UHI Δ °C · крошни %",
    scatterTitle: "Топлина наспроти крошни",
    scatterSub: "Долу десно е здраво; горе лево е топло и голо",
    xAxis: "Покриеност со крошни (%)",
    yAxis: "UHI Δ (°C)",
    hotBare: "Топло и голо",
    impervious: "Непропустлива површина",
    activeTrees: "Активни дрвја",
    removedTrees: "Отстранети дрвја",
    unfulfilled: "Неисполнети обврски (дрвја)",
    overdueTrees: "Задоцнети дрвја",
    verifiedReplacement: "Верификувани замени",
    priority: "Приоритет",
    flagsWhy: "Зошто е тука",
    reasonLabels: {
      elevated_urban_heat_island: "Зголемен топлински остров",
      low_biotope_canopy: "Ниска покриеност",
      overdue_compensatory_obligations: "Задоцнети обврски",
      uncompensated_canopy_loss: "Некомпензирана загуба",
    },
    tierLabels: { critical: "Критичен", high: "Висок", medium: "Среден", moderate: "Умерен", low: "Низок" },
    focusOnMap: "Отвори на мапа",

    toastSignedIn: "Пријавени како {name}",
    toastExported: "Извезено {layer} · катастар v{v}",
    toastObligation: "{id} → {status}",
    chatExtra: {
      sources: "Извори",
      evidence: "Докази",
      evidenceEmpty: "Цитираните записи се појавуваат тука. Изберете цитат за да го прочитате изворот.",
      newChat: "Нов разговор",
      composerHint: "Enter за испраќање · Shift+Enter за нов ред",
      readerBoth: "Двата",
      loadingSource: "Се вчитува изворот…",
      citedPassage: "Цитиран пасус",
      emptyTitle: "Прашајте за одобрени дрвја, видови или обврски",
      streaming: "Пишува…",
    },
  },
  sq: {
    brand: "Tryeza e Kadastrës së Gjelbër",
    brandSub: "Shkup · NP Parqe dhe Gjelbërim",
    crumbRoot: "Qyteti i Shkupit",
    nav: { review: "Shqyrtimi i lejeve", spatial: "Hapësira & bisedë", obligations: "Detyrimet", impact: "Nxehtësia & kurorat" },
    navShort: { review: "Shqyrtim", spatial: "Harta", obligations: "Detyrime", impact: "Ndikim" },
    navLabel: "Hapësira e punës",
    menu: "Hap navigimin",
    closeNav: "Mbyll navigimin",
    skip: "Kalo te përmbajtja",
    language: "Gjuha",
    portalTag: "INTERNAL STAFF PORTAL · V1",
    noticeLabel: "Vetëm për stafin",
    more: "Më shumë",
    less: "Më pak",
    close: "Mbyll",
    session: "Sesioni",
    devRole: "Roli dev",
    roleShort: { cadastre_approver: "Miratues", cadastre_reviewer: "Rishikues", gis_planner: "GIS" },
    oidcToggle: "Hyrje OIDC në prodhim",
    signedOut: "Pa hyrje",
    cadastreStats: "Kadastra zyrtare",
    trees: "pemë",
    zones: "zona",
    pending: "në pritje",
    exportBtn: "Eksporto",
    exportTitle: "Shtresat GeoJSON",
    exportSub: "RFC 7946 · EPSG:4326 · me version",
    layers: {
      cadastre: { title: "Kadastra Zyrtare e Gjelbër", sub: "Vetëm pemë dhe zona të gjelbra të miratuara" },
      obligations: { title: "Regjistri i detyrimeve", sub: "Mbjellje kompensuese, jashtë kadastrës" },
      priority: { title: "Gjelbërim prioritar", sub: "10 komuna · synthetic_demo_layers" },
    },
    auditBtn: "Auditimi",
    auditSub: "Vetëm shtim · më të rejat së pari",
    auditEmpty: "Ende pa ngjarje auditimi.",
    outboxTitle: "Radha e indeksit të bisedës ka regjistrime në pritje",
    outboxBody: "Disa regjistrime të miratuara ende nuk kanë arritur në indeksin e bisedës. Sinkronizo për t'i provuar sërish.",
    reconcile: "Sinkronizo tani",
    reconciled: "Indeksi u sinkronizua: {processed}/{total} me sukses, {pending} në pritje.",

    reviewTitle: "Shqyrtimi i lejeve",
    reviewDesc: "Nxirrni lejet e prerjes, pjesët e PDU-së dhe planet e situatës, pastaj miratoni saktësisht çfarë hyn në Kadastrën Zyrtare të Gjelbër. Pemët zëvendësuese të planifikuara shkojnë në Regjistrin e detyrimeve.",
    intakeTitle: "Dokument i ri",
    intakeSub: "Emrat e investitorëve dhe numrat EMBG anonimizohen para ruajtjes",
    samplesLabel: "Shembuj sintetikë",
    samples: { ambiguous: "PK e paqartë", albanian: "Leje në shqip", ocr: "OCR i dobët", dxf: "Plan DXF", dwg: "DWG → 415" },
    dropTitle: "Lësho një skedar ose shfleto",
    dropSub: ".pdf · .docx · .xlsx · .dxf · .csv · .geojson · .txt",
    clearFile: "Hiq skedarin",
    extracting: "Duke nxjerrë…",
    queueTitle: "Radha e propozimeve",
    queueSub: "{pending} në pritje · {total} gjithsej",
    statusLabels: { pending_review: "Në pritje", approved: "Miratuar", rejected: "Refuzuar" },
    flagLabels: {
      ambiguous_parcel: "Parcelë e paqartë",
      unmatched_parcel: "Parcelë e papërputhur",
      missing_parcel_identifier: "Mungon PK",
      low_confidence_ocr: "OCR me besueshmëri të ulët",
      pii_manual_review_required: "Të dhëna personale për kontroll",
      undeclared_crs_requires_verification: "CRS i padeklaruar",
      implausible_dbh_requires_review: "DBH i pabesueshëm",
      ambiguous_botanical_taxon_requires_review: "Takson i paqartë",
      species_mismatch_requires_review: "Mospërputhje lloji",
      refused_permit_no_cadastre_removal: "Leje e refuzuar",
      removal_permit_zero_removals_extracted: "Pa heqje",
      no_structured_items_extracted_manual_review_required: "Asgjë e nxjerrë",
      experimental_cad_requires_representative_validation: "Lexim eksperimental CAD",
      ocr_missing_mkd_sqi_traineddata: "Mungon paketa gjuhësore OCR",
      ocr_unavailable_manual_entry_required: "OCR i padisponueshëm",
      ocr_failed_manual_entry_required: "OCR dështoi",
      ocr_empty_manual_entry_required: "OCR nuk gjeti tekst",
    },
    noFlags: "Pa shenja bllokuese. Gati për miratuesin.",
    confidence: "besueshmëri",
    inspectorEmptyTitle: "Zgjidhni një propozim",
    inspectorEmptyBody: "Zgjidhni një propozim nga radha ose nxirrni një dokument të ri për të krahasuar ndryshimet në kadastër dhe detyrime.",
    parcel: "Parcela",
    municipality: "Komuna",
    method: "Metoda",
    committedAs: "Regjistruar si kadastra v{v}",
    piiBadge: "Anonimizuar · {n}",
    splitTitle: "Ndarja kundër greenwashing",
    splitSub: "Vetëm faktet e kryera ndryshojnë kadastrën zyrtare. Mbjelljet e premtuara mbeten në Regjistrin e detyrimeve deri në verifikim në terren.",
    cadastreCol: "Kadastra Zyrtare e Gjelbër",
    cadastreColSub: "Vetëm fakte të kryera",
    obligationCol: "Regjistri i detyrimeve",
    obligationColSub: "Jashtë deri në verifikim në terren",
    removeTree: "Heqje peme",
    plantObligation: "Detyrim mbjelljeje",
    due: "afati",
    noDue: "pa afat",
    dbh: "DBH",
    circumference: "perim.",
    willBePlanned: "statusi → planifikuar",
    flagsTitle: "Kushtet e miratimit",
    candidatesTitle: "Parcela kandidate",
    candidatesHint: "Zgjidhni komunën kadastrale (KK) të saktë për këtë PK.",
    sourceTitle: "Burimi i anonimizuar",
    provenanceTitle: "Prejardhja e fushave",
    needsCheck: "kontrollo",
    decisionTitle: "Vendimi",
    decisionSub: "expected_cadastre_version {v}",
    reviewerNotApprover: "Rishikuesit mund të ruajnë ndryshime. Miratimi kërkon rolin cadastre_approver (serveri kthen 403).",
    plannerReadOnly: "Planifikuesit GIS kanë qasje vetëm për lexim.",
    errTitles: {
      "403": "Pa autorizim · HTTP 403",
      "409": "Kadastra ka ndryshuar · HTTP 409",
      "415": "Format i pambështetur · HTTP 415",
      "422": "Kusht miratimi i hapur · HTTP 422",
      generic: "Kërkesa dështoi",
    },
    errHints: {
      "403": "Kaloni te roli Miratues ose kërkojini një miratuesi të autorizuar.",
      "409": "Dikush regjistroi një version më të ri të kadastrës. Përputheni sërish propozimin, kontrolloni rezultatin dhe pastaj miratoni.",
      "415": "DWG është i bllokuar (lexues GPL / pronësorë). Eksportojeni në DXF ose GeoJSON.",
      "422": "Zgjidhni fushat e shënuara (KK, OCR, të dhëna personale), ruani, pastaj miratoni.",
      generic: "",
    },
    refreshQueue: "Rifresko radhën",
    rematch: "Rifresko dhe përputh sërish",
    decisionDone: { edit: "Ndryshimet u ruajtën dhe u përputhën sërish", approve: "Miratuar dhe regjistruar në kadastër", reject: "Propozimi u refuzua" },
    matched: "U përputh {permit} → {id}",
    closedTitle: "Vendimi u regjistrua",
    closedBody: "Ky propozim është i mbyllur. Efektet janë në regjistrin e auditimit.",
    backToQueue: "Radha",

    spatialTitle: "Kërkim hapësinor & bisedë",
    spatialDesc: "Rreze metrike në EPSG:32634 mbi kadastrën zyrtare, zonat e gjelbra dhe detyrimet. Biseda përdor vetëm regjistrime të miratuara.",
    presetsLabel: "Vendet",
    radius: "Rrezja",
    coordinates: "Pika (WGS84)",
    mapHint: "Klikoni kudo në hartë për të kërkuar atë pikë",
    mapAria: "Harta e Kadastrës së Gjelbër të Shkupit: pemë, zona të gjelbra dhe detyrime",
    legend: {
      active: "Pemë aktive",
      removed: "E hequr",
      zone: "Zonë e gjelbër",
      obligation: "Detyrim (jashtë kadastrës)",
      counted: "Detyrim (verifikuar)",
      radius: "Rrezja",
    },
    resultsTitle: "Brenda rrezes",
    resultsEmpty: "Asgjë brenda kësaj rrezeje.",
    treesNear: "Pemë të kadastrës",
    zonesNear: "Zona të gjelbra",
    oblNear: "Detyrime mbjelljeje",
    inside: "brenda",
    removed: "e hequr",
    chatSub: "Vetëm korpus i miratuar · review_status_approved",
    zoomCity: "Qyteti",
    zoomSite: "Vendi",
    zoomLabel: "Zmadhimi i hartës",

    oblTitle: "Detyrimet e mbjelljes",
    oblDesc: "Mbjellje kompensuese e premtuar me leje. Këto pemë nuk numërohen në kadastrën zyrtare derisa miratuesi t'i verifikojë në terren.",
    excludedTrees: "Pemë të përjashtuara",
    verifiedOf: "{v} nga {r} të verifikuara",
    dueIn: "afati pas {d} d",
    overdueBy: "{d} d vonesë",
    treesVerifiedLabel: "Pemë të verifikuara",
    oblEmpty: "Asnjë detyrim për këtë filtër.",
    chatIndex: "Indeksi i bisedës",
    oblExecutedShort: "Të kryera",
    oblVerifiedShort: "Të verifikuara",
    oblReadOnly: "Planifikuesit GIS kanë vetëm qasje leximi te detyrimet.",
    oblVerifyRole: "Rishikuesit mund ta shënojnë mbjelljen si të kryer. Verifikimi në kadastër kërkon cadastre_approver.",

    impactTitle: "Ishulli i nxehtësisë & kurorat",
    impactDesc: "Dhjetë komuna të renditura sipas prioritetit të gjelbërimit: nxehtësia, mbulimi me kurora, humbja dhe detyrimet e vonuara.",
    rankTitle: "Renditja sipas prioritetit",
    rankSub: "UHI Δ °C · kurora %",
    scatterTitle: "Nxehtësia kundrejt kurorave",
    scatterSub: "Poshtë djathtas është e shëndetshme; lart majtas është e nxehtë dhe e zhveshur",
    xAxis: "Mbulimi me kurora (%)",
    yAxis: "UHI Δ (°C)",
    hotBare: "E nxehtë & e zhveshur",
    impervious: "Sipërfaqe e papërshkueshme",
    activeTrees: "Pemë aktive",
    removedTrees: "Pemë të hequra",
    unfulfilled: "Pemë detyrimi të paplotësuara",
    overdueTrees: "Pemë me vonesë",
    verifiedReplacement: "Zëvendësime të verifikuara",
    priority: "Prioriteti",
    flagsWhy: "Pse renditet këtu",
    reasonLabels: {
      elevated_urban_heat_island: "Ishull nxehtësie i lartë",
      low_biotope_canopy: "Mbulim i ulët",
      overdue_compensatory_obligations: "Detyrime me vonesë",
      uncompensated_canopy_loss: "Humbje e pakompensuar",
    },
    tierLabels: { critical: "Kritik", high: "I lartë", medium: "Mesatar", moderate: "I moderuar", low: "I ulët" },
    focusOnMap: "Hap në hartë",

    toastSignedIn: "Hyrë si {name}",
    toastExported: "U eksportua {layer} · kadastra v{v}",
    toastObligation: "{id} → {status}",
    chatExtra: {
      sources: "Burimet",
      evidence: "Dëshmitë",
      evidenceEmpty: "Regjistrimet e cituara shfaqen këtu. Zgjidhni një citim për të lexuar burimin.",
      newChat: "Bisedë e re",
      composerHint: "Enter për të dërguar · Shift+Enter për rresht të ri",
      readerBoth: "Të dyja",
      loadingSource: "Duke ngarkuar burimin…",
      citedPassage: "Pasazh i cituar",
      emptyTitle: "Pyesni për pemë, lloje ose detyrime të miratuara",
      streaming: "Duke shkruar…",
    },
  },
};

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? `{${key}}`));
}
