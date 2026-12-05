// SPDX-License-Identifier: Apache-2.0
import type { ChatLabels } from "@genai-cities/genie-ui";
import type { PristinaLocale } from "./locales.ts";

export interface UiCopy {
  brand: string;
  brandSub: string;
  crumbRoot: string;
  nav: { corridors: string; flags: string; chat: string; feedback: string };
  navShort: { corridors: string; flags: string; chat: string; feedback: string };
  navLabel: string;
  menu: string;
  closeNav: string;
  skip: string;
  language: string;
  themeToDark: string;
  themeToLight: string;
  kpiLinesSub: string;
  kpiFlagsSub: string;
  kpiStaleSub: string;
  kpiGapsSub: string;
  legendHot: string;
  preparatoryLabel: string;
  more: string;
  less: string;
  snapshot: string;
  session: string;
  devRole: string;
  plannerShort: string;
  analystShort: string;
  oidcToggle: string;
  readOnly: string;
  noBorders: string;
  corridorsTitle: string;
  corridorsDesc: string;
  lines: string;
  legendInterchange: string;
  legendExit: string;
  legendGap: string;
  legendCovered: string;
  legendStale: string;
  outsideShort: string;
  stopSequence: string;
  gpsAge: string;
  gpsCoverage: string;
  withheldTitle: string;
  withheldBody: string;
  evidenceDocs: string;
  deltaDesc: string;
  newlyTriggered: string;
  resolved: string;
  persisting: string;
  nearestStop: string;
  routeComplaints: string;
  edgeComplaints: string;
  distanceToStop: string;
  flagsTitle: string;
  flagsDesc: string;
  thresholdProfile: string;
  editThresholds: string;
  hideThresholds: string;
  runPersist: string;
  runPreview: string;
  persisted: string;
  previewOnly: string;
  filterAll: string;
  filterRoutes: string;
  filterAreas: string;
  triggeredRule: string;
  metricsTitle: string;
  auditTrail: string;
  pending: string;
  noFlagsTitle: string;
  noFlagsBody: string;
  selectFlag: string;
  engine: string;
  recorded: string;
  viewOnMap: string;
  chatTitle: string;
  chatDesc: string;
  scope: string;
  feedbackTitle: string;
  feedbackDesc: string;
  cellsTotal: string;
  primarySuppressed: string;
  complementSuppressed: string;
  complementShort: string;
  legendPrimary: string;
  legendComplement: string;
  dpiaTitle: string;
  scrapingOff: string;
  mentions: string;
  threshold: string;
  noData: string;
  downloadStarted: string;
  routesLoaded: string;
  hours: string;
  minutes: string;
  meters: string;
  kilometers: string;
  flagCount: string;
  insideCount: string;
  reset: string;
  defaultLabel: string;
  permitToggle: string;
  scopeTransit: string;
  scopeBoth: string;
  placeholderTag: string;
  modifiedCount: string;
  minGpsCoverage: string;
  flagsNow: string;
  flagsPreviewed: string;
  withheld: string;
  suppressionFloor: string;
  legendNone: string;
  passages: Partial<Record<Intl.LDMLPluralRule, string>> & { other: string };
  docTitle: string;
  chatExtra: Partial<ChatLabels>;
}

export const UI_COPY: Record<PristinaLocale, UiCopy> = {
  en: {
    brand: "Transit Intelligence Studio",
    brandSub: "Pristina, Kosovo¹ · Mobility Department",
    crumbRoot: "Mobility Department",
    nav: { corridors: "Corridors", flags: "Review Flags", chat: "Evidence Chat", feedback: "Resident Feedback" },
    navShort: { corridors: "Corridors", flags: "Flags", chat: "Chat", feedback: "Feedback" },
    navLabel: "Workspace",
    menu: "Open navigation",
    closeNav: "Close navigation",
    skip: "Skip to content",
    language: "Language",
    themeToDark: "Switch to dark mode",
    themeToLight: "Switch to light mode",
    kpiLinesSub: "{n} sufficient",
    kpiFlagsSub: "{n} pending review",
    kpiStaleSub: "GPS > {h} h",
    kpiGapsSub: "at {m} m walk",
    legendHot: "≥ {n} reports (30d)",
    preparatoryLabel: "Preparatory only",
    more: "More",
    less: "Less",
    snapshot: "Snapshot",
    session: "Session",
    devRole: "Dev role",
    plannerShort: "Planner",
    analystShort: "Analyst",
    oidcToggle: "Production OIDC sign-in",
    readOnly: "Read-only",
    noBorders: "No political borders drawn",
    corridorsTitle: "Corridor intelligence",
    corridorsDesc:
      "Municipal stop schematic with straight-line walking catchments. Select a line to inspect reliability against placeholder thresholds.",
    lines: "Lines",
    legendInterchange: "Interchange",
    legendExit: "Continues outside Pristina jurisdiction",
    legendGap: "Neighborhood beyond catchment",
    legendCovered: "Neighborhood within catchment",
    legendStale: "Stale GPS",
    outsideShort: "Outside",
    stopSequence: "Stop sequence",
    gpsAge: "GPS feed age",
    gpsCoverage: "GPS coverage",
    withheldTitle: "Insufficient evidence — metrics withheld",
    withheldBody:
      "The GPS feed is {age} h old (limit {maxAge} h) with {cov}% coverage (minimum {minCov}%). Headway and delay are not computed and no operational inference should be drawn for this line.",
    evidenceDocs: "Evidence documents",
    deltaDesc: "{from} → {to}",
    newlyTriggered: "Newly triggered",
    resolved: "Resolved",
    persisting: "Persisting",
    nearestStop: "Nearest stop",
    routeComplaints: "Route complaints (30d)",
    edgeComplaints: "Edge-area complaints (30d)",
    distanceToStop: "Distance to nearest stop",
    flagsTitle: "Review flags workstation",
    flagsDesc:
      "Deterministic, rule-based flags for planner review. Each flag is preparatory evidence with an append-only disposition trail.",
    thresholdProfile: "Threshold profile",
    editThresholds: "Edit thresholds",
    hideThresholds: "Hide thresholds",
    runPersist: "Evaluate & persist",
    runPreview: "Preview evaluation",
    persisted: "Persisted",
    previewOnly: "Preview only",
    filterAll: "All",
    filterRoutes: "Lines",
    filterAreas: "Neighborhoods",
    triggeredRule: "Triggered rule",
    metricsTitle: "Metrics against placeholder thresholds",
    auditTrail: "Audit trail",
    pending: "Pending review",
    noFlagsTitle: "No flags for this snapshot",
    noFlagsBody: "Run the deterministic evaluation to generate preparatory review flags.",
    selectFlag: "Select a flag to inspect its evidence.",
    engine: "Engine",
    recorded: "Disposition recorded",
    viewOnMap: "View on map",
    chatTitle: "Evidence chat",
    chatDesc: "Grounded answers over approved municipal transit records, with every claim traceable to its source passage.",
    scope: "Scope",
    feedbackTitle: "Resident feedback",
    feedbackDesc:
      "Aggregate view of resident reports with k-anonymity suppression. Counts never confirm adequate coverage.",
    cellsTotal: "Reporting cells",
    primarySuppressed: "Primary suppression",
    complementSuppressed: "Complementary suppression",
    complementShort: "complement",
    legendPrimary: "Fewer than k reports",
    legendComplement: "Hidden to prevent recovery by subtraction",
    dpiaTitle: "DPIA required before any live use",
    scrapingOff: "Scraping disabled",
    mentions: "Mentions",
    threshold: "Threshold",
    noData: "No data",
    downloadStarted: "Download started",
    routesLoaded: "Workspace synced",
    hours: "h",
    minutes: "min",
    meters: "m",
    kilometers: "km",
    flagCount: "flags",
    insideCount: "{inside} of {total} stops inside Pristina",
    reset: "Reset",
    defaultLabel: "default",
    permitToggle: "Include permitting docs",
    scopeTransit: "Transit only",
    scopeBoth: "Transit + Permitting",
    placeholderTag: "Placeholder thresholds",
    modifiedCount: "{n} modified",
    minGpsCoverage: "Minimum GPS coverage (%)",
    flagsNow: "{n} flags now",
    flagsPreviewed: "{n} with these thresholds",
    withheld: "withheld",
    suppressionFloor: "Suppression floor",
    legendNone: "No reports",
    passages: { one: "passage", other: "passages" },
    docTitle: "Transit Intelligence Studio · Pristina, Kosovo¹",
    chatExtra: {
      sources: "Sources",
      evidence: "Evidence",
      evidenceEmpty: "Cited sources appear here. Select one to compare the English SSOT passage with the original-language record.",
      newChat: "New conversation",
      composerHint: "Enter to send · Shift + Enter for a new line",
      readerBoth: "Both",
      loadingSource: "Loading source…",
      citedPassage: "Cited passage",
      emptyTitle: "Ask the transit evidence base",
      streaming: "Composing grounded answer",
      translationNative: "Answered from original-language sources",
    },
  },
  sq: {
    brand: "Studio i Inteligjencës së Transportit",
    brandSub: "Prishtinë, Kosovë¹ · Departamenti i Mobilitetit",
    crumbRoot: "Departamenti i Mobilitetit",
    nav: { corridors: "Korridoret", flags: "Sinjalizimet", chat: "Biseda me prova", feedback: "Komentet e banorëve" },
    navShort: { corridors: "Korridoret", flags: "Sinjalizime", chat: "Biseda", feedback: "Komente" },
    navLabel: "Hapësira e punës",
    menu: "Hap navigimin",
    closeNav: "Mbyll navigimin",
    skip: "Kalo te përmbajtja",
    language: "Gjuha",
    themeToDark: "Kalo në pamjen e errët",
    themeToLight: "Kalo në pamjen e ndritshme",
    kpiLinesSub: "{n} me prova",
    kpiFlagsSub: "{n} në pritje",
    kpiStaleSub: "GPS > {h} orë",
    kpiGapsSub: "në {m} m ecje",
    legendHot: "≥ {n} raportime (30d)",
    preparatoryLabel: "Vetëm përgatitore",
    more: "Më shumë",
    less: "Më pak",
    snapshot: "Gjendja",
    session: "Sesioni",
    devRole: "Roli (dev)",
    plannerShort: "Planifikues",
    analystShort: "Analist",
    oidcToggle: "Hyrje OIDC (prodhim)",
    readOnly: "Vetëm lexim",
    noBorders: "Pa kufij politikë",
    corridorsTitle: "Inteligjenca e korridoreve",
    corridorsDesc:
      "Skemë komunale e stacioneve me rreze ecjeje në vijë të drejtë. Zgjidhni një linjë për ta krahasuar me kufijtë vendmbajtës.",
    lines: "Linjat",
    legendInterchange: "Ndërrim linje",
    legendExit: "Vazhdon jashtë juridiksionit të Prishtinës",
    legendGap: "Lagje jashtë rrezes",
    legendCovered: "Lagje brenda rrezes",
    legendStale: "GPS i vjetruar",
    outsideShort: "Jashtë",
    stopSequence: "Radha e stacioneve",
    gpsAge: "Mosha e GPS",
    gpsCoverage: "Mbulimi GPS",
    withheldTitle: "Prova të pamjaftueshme — metrikat nuk shfaqen",
    withheldBody:
      "Të dhënat GPS janë {age} orë të vjetra (kufiri {maxAge} orë) me mbulim {cov}% (minimumi {minCov}%). Intervali dhe vonesa nuk llogariten dhe nuk duhet nxjerrë asnjë përfundim operacional për këtë linjë.",
    evidenceDocs: "Dokumentet e provave",
    deltaDesc: "{from} → {to}",
    newlyTriggered: "Të reja",
    resolved: "Të zgjidhura",
    persisting: "Të vazhdueshme",
    nearestStop: "Stacioni më i afërt",
    routeComplaints: "Ankesa për linjë (30d)",
    edgeComplaints: "Ankesa periferike (30d)",
    distanceToStop: "Distanca deri te stacioni",
    flagsTitle: "Stacioni i shqyrtimit të sinjalizimeve",
    flagsDesc:
      "Sinjalizime deterministike të bazuara në rregulla për shqyrtim nga planifikuesi. Çdo sinjalizim është provë përgatitore me regjistër shtesë të vendimeve.",
    thresholdProfile: "Profili i kufijve",
    editThresholds: "Ndrysho kufijtë",
    hideThresholds: "Fshih kufijtë",
    runPersist: "Vlerëso dhe ruaj",
    runPreview: "Parapamje e vlerësimit",
    persisted: "E ruajtur",
    previewOnly: "Vetëm parapamje",
    filterAll: "Të gjitha",
    filterRoutes: "Linjat",
    filterAreas: "Lagjet",
    triggeredRule: "Rregulli i aktivizuar",
    metricsTitle: "Metrikat kundrejt kufijve vendmbajtës",
    auditTrail: "Gjurma e auditimit",
    pending: "Në pritje",
    noFlagsTitle: "Asnjë sinjalizim për këtë gjendje të dhënash",
    noFlagsBody: "Ekzekutoni vlerësimin deterministik për të krijuar sinjalizime përgatitore.",
    selectFlag: "Zgjidhni një sinjalizim për të parë provat.",
    engine: "Motori",
    recorded: "Vendimi u regjistrua",
    viewOnMap: "Shiko në hartë",
    chatTitle: "Biseda me prova",
    chatDesc: "Përgjigje të bazuara në të dhënat e miratuara komunale të transportit, secila e gjurmueshme te pasazhi burimor.",
    scope: "Fusha",
    feedbackTitle: "Komentet e banorëve",
    feedbackDesc:
      "Pamje e agreguar e raportimeve me shtypje k-anonimiteti. Numrat nuk konfirmojnë kurrë mbulim të mjaftueshëm.",
    cellsTotal: "Qeliza raportimi",
    primarySuppressed: "Shtypje parësore",
    complementSuppressed: "Shtypje plotësuese",
    complementShort: "plotësuese",
    legendPrimary: "Më pak se k raportime",
    legendComplement: "E fshehur për të parandaluar zbritjen",
    dpiaTitle: "Kërkohet DPIA para çdo përdorimi real",
    scrapingOff: "Mbledhja automatike e çaktivizuar",
    mentions: "Përmendje",
    threshold: "Kufiri",
    noData: "Pa të dhëna",
    downloadStarted: "Shkarkimi filloi",
    routesLoaded: "Hapësira u sinkronizua",
    hours: "orë",
    minutes: "min",
    meters: "m",
    kilometers: "km",
    flagCount: "sinjalizime",
    insideCount: "{inside} nga {total} stacione brenda Prishtinës",
    reset: "Rivendos",
    defaultLabel: "parazgjedhje",
    permitToggle: "Përfshi dokumentet e lejeve",
    scopeTransit: "Vetëm transport",
    scopeBoth: "Transport + Leje",
    placeholderTag: "Kufij vendmbajtës",
    modifiedCount: "{n} të ndryshuar",
    minGpsCoverage: "Mbulimi min. GPS (%)",
    flagsNow: "{n} sinjalizime tani",
    flagsPreviewed: "{n} me këta kufij",
    withheld: "pa shfaqur",
    suppressionFloor: "Pragu i shtypjes",
    legendNone: "Asnjë raportim",
    passages: { one: "pasazh", other: "pasazhe" },
    docTitle: "Studio i Inteligjencës së Transportit · Prishtinë, Kosovë¹",
    chatExtra: {
      sources: "Burimet",
      evidence: "Provat",
      evidenceEmpty: "Burimet e cituara shfaqen këtu. Zgjidhni një për të krahasuar pasazhin SSOT në anglisht me origjinalin.",
      newChat: "Bisedë e re",
      composerHint: "Enter për ta dërguar · Shift + Enter për rresht të ri",
      readerBoth: "Të dyja",
      loadingSource: "Duke ngarkuar burimin…",
      citedPassage: "Pasazhi i cituar",
      emptyTitle: "Pyetni bazën e provave të transportit",
      streaming: "Duke hartuar përgjigjen e bazuar në prova",
      translationNative: "Përgjigje nga burimet në gjuhën origjinale",
      translationOffline: "Shfaqet në anglisht · modeli i përkthimit jashtë linje",
      translationFailed: "Shfaqet në anglisht · përkthimi nuk është i disponueshëm",
      translationRefused: "Gjuha nuk është aktivizuar",
    },
  },
  sr: {
    brand: "Студио за анализу превоза",
    brandSub: "Приштина, Косово¹ · Одељење за мобилност",
    crumbRoot: "Одељење за мобилност",
    nav: { corridors: "Коридори", flags: "Ознаке за преглед", chat: "Разговор са доказима", feedback: "Пријаве грађана" },
    navShort: { corridors: "Коридори", flags: "Ознаке", chat: "Разговор", feedback: "Пријаве" },
    navLabel: "Радни простор",
    menu: "Отвори навигацију",
    closeNav: "Затвори навигацију",
    skip: "Пређи на садржај",
    language: "Језик",
    themeToDark: "Пребаци на тамни режим",
    themeToLight: "Пребаци на светли режим",
    kpiLinesSub: "{n} довољно",
    kpiFlagsSub: "{n} чека преглед",
    kpiStaleSub: "GPS > {h} ч",
    kpiGapsSub: "на {m} м хода",
    legendHot: "≥ {n} пријава (30д)",
    preparatoryLabel: "Само припремно",
    more: "Више",
    less: "Мање",
    snapshot: "Снимак",
    session: "Сесија",
    devRole: "Улога (dev)",
    plannerShort: "Планер",
    analystShort: "Аналитичар",
    oidcToggle: "OIDC пријава (продукција)",
    readOnly: "Само читање",
    noBorders: "Без политичких граница",
    corridorsTitle: "Анализа коридора",
    corridorsDesc:
      "Општинска шема стајалишта са пешачким радијусима у правој линији. Изаберите линију да је упоредите са привременим праговима.",
    lines: "Линије",
    legendInterchange: "Преседање",
    legendExit: "Наставља ван надлежности Приштине",
    legendGap: "Насеље ван радијуса",
    legendCovered: "Насеље унутар радијуса",
    legendStale: "Застарели GPS",
    outsideShort: "Ван",
    stopSequence: "Редослед стајалишта",
    gpsAge: "Старост GPS података",
    gpsCoverage: "GPS покривеност",
    withheldTitle: "Недовољно доказа — метрике нису приказане",
    withheldBody:
      "GPS подаци су стари {age} сати (граница {maxAge} сати) уз покривеност од {cov}% (минимум {minCov}%). Интервал и кашњење се не рачунају и не треба изводити оперативне закључке за ову линију.",
    evidenceDocs: "Документи са доказима",
    deltaDesc: "{from} → {to}",
    newlyTriggered: "Нове",
    resolved: "Решене",
    persisting: "Трајне",
    nearestStop: "Најближе стајалиште",
    routeComplaints: "Пријаве по линији (30д)",
    edgeComplaints: "Пријаве рубних насеља (30д)",
    distanceToStop: "Удаљеност до стајалишта",
    flagsTitle: "Радна станица за преглед ознака",
    flagsDesc:
      "Детерминистичке ознаке засноване на правилима за преглед планера. Свака ознака је припремни доказ са додатним ревизионим трагом одлука.",
    thresholdProfile: "Профил прагова",
    editThresholds: "Измени прагове",
    hideThresholds: "Сакриј прагове",
    runPersist: "Процени и сачувај",
    runPreview: "Преглед процене",
    persisted: "Сачувано",
    previewOnly: "Само преглед",
    filterAll: "Све",
    filterRoutes: "Линије",
    filterAreas: "Насеља",
    triggeredRule: "Активирано правило",
    metricsTitle: "Метрике у односу на привремене прагове",
    auditTrail: "Ревизиони траг",
    pending: "Чека преглед",
    noFlagsTitle: "Нема ознака за овај снимак",
    noFlagsBody: "Покрените детерминистичку процену да бисте добили припремне ознаке.",
    selectFlag: "Изаберите ознаку да бисте прегледали доказе.",
    engine: "Мотор",
    recorded: "Одлука је уписана",
    viewOnMap: "Прикажи на мапи",
    chatTitle: "Разговор са доказима",
    chatDesc: "Одговори засновани на одобреним општинским подацима о превозу, сваки следљив до изворног пасуса.",
    scope: "Обим",
    feedbackTitle: "Пријаве грађана",
    feedbackDesc:
      "Збирни преглед пријава уз k-анонимно потискивање. Бројеви никада не потврђују довољну покривеност.",
    cellsTotal: "Ћелије пријава",
    primarySuppressed: "Примарно потискивање",
    complementSuppressed: "Допунско потискивање",
    complementShort: "допунско",
    legendPrimary: "Мање од k пријава",
    legendComplement: "Сакривено ради спречавања одузимања",
    dpiaTitle: "DPIA је обавезна пре стварне употребе",
    scrapingOff: "Аутоматско прикупљање искључено",
    mentions: "Помињања",
    threshold: "Праг",
    noData: "Нема података",
    downloadStarted: "Преузимање је почело",
    routesLoaded: "Радни простор синхронизован",
    hours: "ч",
    minutes: "мин",
    meters: "м",
    kilometers: "км",
    flagCount: "ознака",
    insideCount: "{inside} од {total} стајалишта у Приштини",
    reset: "Врати",
    defaultLabel: "подразумевано",
    permitToggle: "Укључи документе о дозволама",
    scopeTransit: "Само превоз",
    scopeBoth: "Превоз + дозволе",
    placeholderTag: "Привремени прагови",
    modifiedCount: "Измењено: {n}",
    minGpsCoverage: "Мин. GPS покривеност (%)",
    flagsNow: "Тренутно ознака: {n}",
    flagsPreviewed: "Са овим праговима: {n}",
    withheld: "ускраћено",
    suppressionFloor: "Праг потискивања",
    legendNone: "Нема пријава",
    passages: { one: "пасус", few: "пасуса", other: "пасуса" },
    docTitle: "Студио за анализу превоза · Приштина, Косово¹",
    chatExtra: {
      sources: "Извори",
      evidence: "Докази",
      evidenceEmpty: "Цитирани извори се појављују овде. Изаберите један да упоредите енглески SSOT пасус са оригиналом.",
      newChat: "Нови разговор",
      composerHint: "Enter за слање · Shift + Enter за нови ред",
      readerBoth: "Оба",
      loadingSource: "Учитавање извора…",
      citedPassage: "Цитирани пасус",
      emptyTitle: "Питајте базу доказа о превозу",
      streaming: "Састављање одговора заснованог на доказима",
      translationNative: "Одговор из извора на изворном језику",
      translationOffline: "Приказано на енглеском · модел за превод није доступан",
      translationFailed: "Приказано на енглеском · превод није успео",
      translationRefused: "Језик није омогућен",
    },
  },
};

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? `{${key}}`));
}
