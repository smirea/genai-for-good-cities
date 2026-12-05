// SPDX-License-Identifier: Apache-2.0
import type { ChatLabels } from "@genai-cities/genie-ui";

export type PristinaLocale = "sq" | "sr" | "en";

export interface LocaleStrings {
  title: string;
  subtitle: string;
  staffBadge: string;
  preparatoryBanner: string;
  footnote: string;
  syntheticNote: string;
  languageLabel: string;
  roleLabel: string;
  plannerRole: string;
  analystRole: string;
  signInPrompt: string;
  signInAction: string;
  oidcPlaceholder: string;
  oidcSignInAction: string;
  close: string;
  chatLabels: ChatLabels;
  tabs: {
    chat: string;
    flags: string;
    profiles: string;
    feedback: string;
  };
  chat: {
    placeholder: string;
    permittingToggle: string;
    permittingHint: string;
    scopeTransitOnly: string;
    scopeWithPermitting: string;
    suggestedPrompts: string[];
  };
  flags: {
    heading: string;
    snapshotLabel: string;
    placeholderWarning: string;
    previewBanner: string;
    preparatoryFlagBadge: string;
    previewActionDisabledHint: string;
    evaluateBtn: string;
    evaluating: string;
    maxHeadwayVar: string;
    maxPeakDelay: string;
    minRouteComplaints: string;
    maxGpsAge: string;
    walkCatchment: string;
    minEdgeComplaints: string;
    downloadMd: string;
    downloadPdf: string;
    inspectSource: string;
    revisionLabel: string;
    loadRevisions: string;
    latestRevision: string;
    evidenceDrawerTitle: string;
    chunksLabel: string;
    originalLabel: string;
    noteRequired: string;
    dispositionHeading: string;
    statusLabel: string;
    notePlaceholder: string;
    saveDisposition: string;
    analystReadOnlyNote: string;
    noDisposition: string;
    statuses: Record<string, string>;
    flagTypes: Record<string, string>;
  };
  profiles: {
    heading: string;
    mapHeading: string;
    catchmentRadiusLabel: string;
    mapLegendPrefix: string;
    mapLegendSuffix: string;
    committeePacketPdf: string;
    packetMd: string;
    linePrefix: string;
    selectRoute: string;
    scheduledHeadway: string;
    observedHeadway: string;
    headwayVariance: string;
    peakDelay: string;
    gpsStatus: string;
    complaints30d: string;
    stopsHeading: string;
    stopIdCol: string;
    nameCol: string;
    coordsCol: string;
    scopeCol: string;
    snapshotDeltaHeading: string;
    colLine: string;
    colStatusChange: string;
    colDeltaHeadway: string;
    colDeltaDelay: string;
    colDeltaComplaints: string;
    suppressedShort: string;
    complaintsHeading: string;
    inJurisdiction: string;
    outsideJurisdiction: string;
    insufficientEvidence: string;
    sufficientData: string;
  };
  feedback: {
    heading: string;
    optionalBadge: string;
    suppressionNotice: string;
    suppressedCellsLabel: string;
    neighborhoodCol: string;
    themeCol: string;
    countCol: string;
    socialHeading: string;
    socialBadge: string;
  };
}

export const LOCALES: Record<PristinaLocale, LocaleStrings> = {
  sq: {
    title: "Prishtinë, Kosovë¹ — Asistenti AI për Planifikimin e Linjave të Transportit",
    subtitle: "Portali i brendshëm i provave paraprake për planifikuesit e mobilitetit komunal (GENIE.AI)",
    staffBadge: "Vetëm për stafin komunal",
    preparatoryBanner:
      "Vetëm prova paraprake. Ky asistent nuk rekomandon, nuk autorizon dhe nuk zbaton ndryshime të linjave, orareve apo stacioneve. Vendimet operacionale mbeten ekskluzivisht te planifikuesit e Departamentit të Mobilitetit të Prishtinës.",
    footnote:
      "¹ Referencat ndaj Kosovës duhet të kuptohen në kontekstin e Rezolutës 1244 (1999) të Këshillit të Sigurimit të OKB-së.",
    syntheticNote:
      "Të dhëna sintetike demonstruese (BUILT_SYNTHETIC) në pritje të integrimit të fazës 2 me Trafiku Urban dhe Prishtina Smart City.",
    languageLabel: "Gjuha",
    roleLabel: "Roli (Modaliteti Dev)",
    plannerRole: "Planifikues i Mobilitetit (Gent)",
    analystRole: "Analist i Mobilitetit (Vetëm lexim)",
    signInPrompt: "Ky portal është i kufizuar për stafin e autorizuar të Departamentit të Mobilitetit.",
    signInAction: "Hyr me token demonstrues",
    oidcPlaceholder: "Keycloak OIDC Bearer JWT (prodhim)",
    oidcSignInAction: "Hyr me OIDC Bearer",
    close: "Mbyll",
    chatLabels: {
      queryRole: "Pyetja",
      assistantRole: "Asistenti GENIE.AI",
      grounded: "Me prova",
      abstained: "Abstenim / Sqarim",
      retrieval: "Kërkimi",
      mode: "Modaliteti",
      translation: "Përkthimi",
      trace: "Gjurma",
      ask: "Pyet",
      retrieving: "Duke kërkuar...",
      sourceViewerLabel: "Shikuesi i provave burimore",
      originalLanguage: "Gjuha origjinale",
      englishSsot: "Anglisht SSOT",
      original: "Origjinali",
      close: "Mbyll",
      bandHigh: "lartë",
      bandModerate: "mesatare",
      bandLow: "ulët",
      bandNone: "asnjë",
    },
    tabs: {
      chat: "Biseda me Prova",
      flags: "Sinjalizimet e Shqyrtimit",
      profiles: "Profilet e Linjave",
      feedback: "Paneli i Komenteve (Opsional)",
    },
    chat: {
      placeholder: "Bëni një pyetje mbi linjat e Trafikut Urban, vonesat ose lagjet...",
      permittingToggle: "Përfshi dokumentet ndër-departamentale të lejeve ndërtimore (opsionale, jashtë MVP fillestar)",
      permittingHint: "E çaktivizuar si parazgjedhje për të respektuar kufirin e MVP-së së transportit.",
      scopeTransitOnly: "Fusha aktive: vetëm të dhënat e miratuara të transportit",
      scopeWithPermitting: "Fusha aktive: transport + leje ndërtimore (ndër-departamentale)",
      suggestedPrompts: [
        "Cilat janë provat e vonesës për linja 3?",
        "Çfarë tregojnë të dhënat për Bregu i Diellit?",
        "Qasja e transportit publik në Mati",
        "Kufiri komunal për Fushë Kosovë në linja 1",
        "Distanca e stacioneve në Veternik",
      ],
    },
    flags: {
      heading: "Motori Deterministik i Sinjalizimeve për Shqyrtim",
      snapshotLabel: "Gjendja e të dhënave (Snapshot)",
      placeholderWarning:
        "Kufijtë e mëposhtëm janë vlera vendmbajtëse të redaktueshme (placeholder_not_municipal_policy), jo politikë zyrtare komunale.",
      previewBanner:
        "Parapamje vetëm për lexim (/flags/preview): rezultatet nuk ruhen në tabelën e përbashkët të sinjalizimeve.",
      preparatoryFlagBadge: "Vetëm sinjalizim përgatitor (pa veprim të propozuar për linjën)",
      previewActionDisabledHint: "I çaktivizuar në modalitetin e parapamjes (/flags/preview)",
      evaluateBtn: "Ekzekuto vlerësimin deterministik",
      evaluating: "Duke vlerësuar...",
      maxHeadwayVar: "Varianca maks. e intervalit (%)",
      maxPeakDelay: "Vonesa maks. në pik (min)",
      minRouteComplaints: "Ankesa min. për linjë (30d)",
      maxGpsAge: "Mosha maks. e GPS (orë)",
      walkCatchment: "Rrezja e ecjes deri te stacioni (m)",
      minEdgeComplaints: "Ankesa min. për lagje periferike (30d)",
      downloadMd: "Shkarko Raportin (MD)",
      downloadPdf: "Shkarko Raportin (PDF)",
      inspectSource: "Shiko burimin",
      revisionLabel: "Revizioni",
      loadRevisions: "Historiku i revizioneve",
      latestRevision: "Aktiv",
      evidenceDrawerTitle: "Provat burimore",
      chunksLabel: "fragmente",
      originalLabel: "Origjinali",
      noteRequired: "Shënoni arsyetimin e planifikuesit para regjistrimit.",
      dispositionHeading: "Vendimi i planifikuesit (regjistër shtesë i pandryshueshëm)",
      statusLabel: "Statusi i shqyrtimit",
      notePlaceholder: "Shënoni arsyetimin e planifikuesit për regjistrin e auditimit...",
      saveDisposition: "Regjistro vendimin",
      analystReadOnlyNote:
        "Roli mobility_analyst ka qasje vetëm për lexim. Ruajtja e vendimit kërkon rolin mobility_planner (kthen 403).",
      noDisposition: "Në pritje të shqyrtimit nga planifikuesi.",
      statuses: {
        acknowledged: "E konfirmuar",
        scheduled_for_review: "E planifikuar për shqyrtim",
        needs_field_check: "Kërkon verifikim në terren",
        dismissed: "E mbyllur pa veprim",
      },
      flagTypes: {
        headway_variance: "Variancë e intervalit",
        peak_delay: "Vonesë në orët e pikut",
        complaint_surge: "Rritje e ankesave",
        insufficient_evidence: "Prova të pamjaftueshme (GPS)",
        demand_mismatch: "Hendek i mbulimit (demand_mismatch)",
        coverage_concern_demand_unknown: "Mbulim periferik (kërkesa e pasigurt)",
      },
    },
    profiles: {
      heading: "Profilet Deterministike të Linjave (Trafiku Urban — Sintetike)",
      mapHeading: "Skema e Korridoreve dhe Rrezja e Ecjes (Pa Kufij Politikë)",
      catchmentRadiusLabel: "Rrezja e ecjes",
      mapLegendPrefix: "Katrorë të gjelbër: brenda rrezes",
      mapLegendSuffix:
        "Katrorë ngjyrë qelibari: jashtë rrezes së ecjes. Vijë e ndërprerë: GPS i vjetruar (Linja 4). Vetëm skemë komunale e stacioneve (pa kufij politikë/shtetërorë).",
      committeePacketPdf: "Paketa e Komitetit PDF",
      packetMd: "Paketa MD",
      linePrefix: "Linja",
      selectRoute: "Zgjidhni linjën",
      scheduledHeadway: "Intervali i planifikuar",
      observedHeadway: "Intervali i vëzhguar",
      headwayVariance: "Varianca e intervalit",
      peakDelay: "Vonesa mesatare në pik",
      gpsStatus: "Statusi i të dhënave GPS",
      complaints30d: "Ankesa (30 ditë)",
      stopsHeading: "Stacionet dhe koordinatat e regjistruara",
      stopIdCol: "ID e stacionit",
      nameCol: "Emri",
      coordsCol: "Koordinatat (WGS84)",
      scopeCol: "Juridiksioni",
      snapshotDeltaHeading: "Ndryshimi ndërmjet gjendjeve të të dhënave",
      colLine: "Linja",
      colStatusChange: "Ndryshimi i statusit",
      colDeltaHeadway: "Ndryshimi i variancës",
      colDeltaDelay: "Ndryshimi i vonesës",
      colDeltaComplaints: "Ndryshimi i ankesave (30d)",
      suppressedShort: "<5 (e shtypur)",
      complaintsHeading: "Ankesat sipas lagjeve",
      inJurisdiction: "Brenda Prishtinës",
      outsideJurisdiction: "Jashtë juridiksionit të Prishtinës",
      insufficientEvidence: "Prova të pamjaftueshme",
      sufficientData: "Të dhëna të mjaftueshme",
    },
    feedback: {
      heading: "Paneli i Komenteve të Banorëve (Funksion Opsional)",
      optionalBadge: "Funksion opsional • Shtypja k >= 5 aktive",
      suppressionNotice:
        "Qelizat lagje-temë me më pak se 5 raportime shtypen automatikisht (<5) për të parandaluar rrezikun e ri-identifikimit.",
      suppressedCellsLabel: "Qeliza të shtypura",
      neighborhoodCol: "Lagjja",
      themeCol: "Tema e raportuar",
      countCol: "Numri (30 ditë)",
      socialHeading: "Sinjalet e komenteve publike (vetëm demonstruese sintetike)",
      socialBadge: "synthetic_demo_only_requires_municipal_export_and_dpia",
    },
  },
  sr: {
    title: "Приштина, Косово¹ — AI асистент за планирање линија јавног превоза",
    subtitle: "Интерни портал припремних доказа за општинске планере мобилности (GENIE.AI)",
    staffBadge: "Само за општинско особље",
    preparatoryBanner:
      "Само припремни докази. Овај асистент не препоручује, не одобрава и не спроводи промене линија, реда вожње или стајалишта. Све оперативне одлуке остају искључиво у надлежности планера Одељења за мобилност Приштине.",
    footnote:
      "¹ Упућивања на Косово треба разумети у контексту Резолуције Савета безбедности УН 1244 (1999).",
    syntheticNote:
      "Синтетички демо подаци (BUILT_SYNTHETIC) до интеграције података Trafiku Urban и Prishtina Smart City у фази 2.",
    languageLabel: "Језик",
    roleLabel: "Улога (Dev режим)",
    plannerRole: "Планер мобилности (Gent)",
    analystRole: "Аналитичар мобилности (само читање)",
    signInPrompt: "Овај портал је намењен искључиво овлашћеном особљу Одељења за мобилност.",
    signInAction: "Пријави се демо токеном",
    oidcPlaceholder: "Keycloak OIDC Bearer JWT (продукција)",
    oidcSignInAction: "Пријава са OIDC Bearer",
    close: "Затвори",
    chatLabels: {
      queryRole: "Упит",
      assistantRole: "GENIE.AI асистент",
      grounded: "Поткрепљено",
      abstained: "Уздржано / Појашњење",
      retrieval: "Претрага",
      mode: "Режим",
      translation: "Превод",
      trace: "Траг",
      ask: "Питај",
      retrieving: "Претраживање...",
      sourceViewerLabel: "Прегледач изворних доказа",
      originalLanguage: "Изворни језик",
      englishSsot: "Енглески SSOT",
      original: "Оригинал",
      close: "Затвори",
      bandHigh: "висока",
      bandModerate: "умерена",
      bandLow: "ниска",
      bandNone: "нема",
    },
    tabs: {
      chat: "Разговор са доказима",
      flags: "Ознаке за преглед линија",
      profiles: "Профили линија",
      feedback: "Пријаве грађана (опционо)",
    },
    chat: {
      placeholder: "Поставите питање о линијама Trafiku Urban, кашњењима или насељима...",
      permittingToggle: "Укључи међуодељенску документацију грађевинских дозвола (опционо, ван почетног MVP)",
      permittingHint: "Искључено подразумевано ради поштовања почетног MVP обима.",
      scopeTransitOnly: "Активни обим: само одобрени подаци о превозу",
      scopeWithPermitting: "Активни обим: превоз + грађевинске дозволе",
      suggestedPrompts: [
        "Какви су докази о кашњењу за линија 3?",
        "Шта показују подаци за Сунчани Брег?",
        "Приступ јавном превозу у Мати",
        "Општинска граница за Косово Поље на линија 1",
        "Удаљеност стајалишта у Ветернику",
      ],
    },
    flags: {
      heading: "Детерминистички мотор ознака за преглед линија",
      snapshotLabel: "Снимак података (Snapshot)",
      placeholderWarning:
        "Приказани прагови су привремене вредности које планер може мењати (placeholder_not_municipal_policy), не званична политика.",
      previewBanner:
        "Преглед само за читање (/flags/preview): резултати се не уписују у заједничку табелу ознака.",
      preparatoryFlagBadge: "Само припремна ознака (без предложене акције за линију)",
      previewActionDisabledHint: "Онемогућено у режиму прегледа (/flags/preview)",
      evaluateBtn: "Покрени детерминистичку процену",
      evaluating: "Процена у току...",
      maxHeadwayVar: "Макс. одступање интервала (%)",
      maxPeakDelay: "Макс. кашњење у шпицу (мин)",
      minRouteComplaints: "Мин. пријава по линији (30д)",
      maxGpsAge: "Макс. старост GPS података (сати)",
      walkCatchment: "Пешачки радијус до стајалишта (м)",
      minEdgeComplaints: "Мин. пријава за рубно насеље (30д)",
      downloadMd: "Преузми извештај (MD)",
      downloadPdf: "Преузми извештај (PDF)",
      inspectSource: "Прегледај извор",
      revisionLabel: "Ревизија",
      loadRevisions: "Историја ревизија",
      latestRevision: "Активна",
      evidenceDrawerTitle: "Изворни докази",
      chunksLabel: "сегмената",
      originalLabel: "Оригинал",
      noteRequired: "Унесите образложење планера пре уписа одлуке.",
      dispositionHeading: "Одлука планера (додавање у ревизиони дневник)",
      statusLabel: "Статус прегледа",
      notePlaceholder: "Унесите образложење планера за ревизиони траг...",
      saveDisposition: "Сачувај одлуку",
      analystReadOnlyNote:
        "Улога mobility_analyst има само право читања. Упис одлуке захтева улогу mobility_planner (враћа 403).",
      noDisposition: "Чека преглед планера мобилности.",
      statuses: {
        acknowledged: "Потврђено",
        scheduled_for_review: "Заказано за преглед",
        needs_field_check: "Потребна теренска провера",
        dismissed: "Одбачено",
      },
      flagTypes: {
        headway_variance: "Одступање интервала",
        peak_delay: "Кашњење у шпицу",
        complaint_surge: "Пораст пријава",
        insufficient_evidence: "Недовољно доказа (GPS)",
        demand_mismatch: "Недостатак покривености (demand_mismatch)",
        coverage_concern_demand_unknown: "Рубна покривеност (непозната потражња)",
      },
    },
    profiles: {
      heading: "Детерминистички профили линија (Trafiku Urban — синтетички)",
      mapHeading: "Шема коридора и пешачког радијуса (без политичких граница)",
      catchmentRadiusLabel: "Пешачки радијус",
      mapLegendPrefix: "Зелени квадрати: унутар радијуса",
      mapLegendSuffix:
        "Наранџасти квадрати: изван пешачког радијуса. Испрекидана линија: застарели GPS (Линија 4). Само општинска шема стајалишта (без политичких/државних граница).",
      committeePacketPdf: "Пакет за одбор PDF",
      packetMd: "Пакет MD",
      linePrefix: "Линија",
      selectRoute: "Изаберите линију",
      scheduledHeadway: "Планирани интервал",
      observedHeadway: "Измерени интервал",
      headwayVariance: "Одступање интервала",
      peakDelay: "Просечно кашњење у шпицу",
      gpsStatus: "Статус GPS података",
      complaints30d: "Пријаве (30 дана)",
      stopsHeading: "Регистрована стајалишта и координате",
      stopIdCol: "ID стајалишта",
      nameCol: "Назив",
      coordsCol: "Координате (WGS84)",
      scopeCol: "Надлежност",
      snapshotDeltaHeading: "Поређење снимака података по периодима",
      colLine: "Линија",
      colStatusChange: "Промена статуса",
      colDeltaHeadway: "Промена одступања",
      colDeltaDelay: "Промена кашњења",
      colDeltaComplaints: "Промена пријава (30д)",
      suppressedShort: "<5 (потиснуто)",
      complaintsHeading: "Пријаве по насељима",
      inJurisdiction: "Унутар Приштине",
      outsideJurisdiction: "Ван надлежности Приштине",
      insufficientEvidence: "Недовољно доказа",
      sufficientData: "Довољни подаци",
    },
    feedback: {
      heading: "Преглед пријава грађана (опциона функционалност)",
      optionalBadge: "Опционо • Потискивање малих бројева k >= 5",
      suppressionNotice:
        "Ћелије насеље-тема са мање од 5 пријава аутоматски су потиснуте (<5) ради заштите приватности.",
      suppressedCellsLabel: "Потиснуте ћелије",
      neighborhoodCol: "Насеље",
      themeCol: "Тема пријаве",
      countCol: "Број (30 дана)",
      socialHeading: "Синтетички сигнали јавног мњења (само за демо)",
      socialBadge: "synthetic_demo_only_requires_municipal_export_and_dpia",
    },
  },
  en: {
    title: "Pristina, Kosovo¹ — Transit Route Planning AI Assistant",
    subtitle: "Internal preparatory evidence workspace for municipal mobility planners (GENIE.AI)",
    staffBadge: "Municipal Staff Only",
    preparatoryBanner:
      "Preparatory evidence only. This assistant never recommends, authorizes, or executes bus route, schedule, or stop changes. All operational transit decisions remain solely with Pristina Mobility Department planners.",
    footnote:
      "¹ References to Kosovo shall be understood to be in the context of Security Council resolution 1244 (1999).",
    syntheticNote:
      "Synthetic municipal fixtures (BUILT_SYNTHETIC) pending Phase 2 Trafiku Urban and Prishtina Smart City data onboarding.",
    languageLabel: "Language",
    roleLabel: "Role (Dev Mode)",
    plannerRole: "Mobility Planner (Gent)",
    analystRole: "Mobility Analyst (Read-only)",
    signInPrompt: "This portal is restricted to authorized Pristina Mobility Department staff.",
    signInAction: "Sign in with local dev token",
    oidcPlaceholder: "Keycloak OIDC Bearer JWT (production)",
    oidcSignInAction: "Sign in with OIDC Bearer",
    close: "Close",
    chatLabels: {
      queryRole: "Query",
      assistantRole: "GENIE.AI Assistant",
      grounded: "Grounded",
      abstained: "Abstained / Clarification",
      retrieval: "Retrieval",
      mode: "Mode",
      translation: "Translation",
      trace: "Trace",
      ask: "Ask",
      retrieving: "Retrieving...",
      sourceViewerLabel: "Source Evidence Viewer",
      originalLanguage: "Original language",
      englishSsot: "English SSOT",
      original: "Original",
      close: "Close",
      bandHigh: "high",
      bandModerate: "moderate",
      bandLow: "low",
      bandNone: "none",
    },
    tabs: {
      chat: "Evidence Chat",
      flags: "Route Review Flags",
      profiles: "Route Profiles",
      feedback: "Resident Feedback (Optional)",
    },
    chat: {
      placeholder: "Ask about Trafiku Urban routes, delays, or Pristina neighborhoods...",
      permittingToggle: "Include cross-department urban development & permitting records (optional, outside MVP)",
      permittingHint: "Off by default to keep initial MVP queries scoped to approved transit data.",
      scopeTransitOnly: "Active scope: approved municipal transit sources only",
      scopeWithPermitting: "Active scope: municipal transit + optional permitting records",
      suggestedPrompts: [
        "What is the delay and headway evidence for Line 3?",
        "Show transit evidence for Bregu i Diellit / Sunčani Breg",
        "Bus coverage in Mati",
        "Jurisdiction scope for Fushë Kosovë on Line 1",
        "Walking distance to bus stops in Veternik",
      ],
    },
    flags: {
      heading: "Deterministic Route Review Flagging Engine",
      snapshotLabel: "Data Snapshot",
      placeholderWarning:
        "Thresholds below are editable demonstration placeholders (placeholder_not_municipal_policy), not official municipal policy.",
      previewBanner:
        "Read-only analyst preview (/flags/preview): results are not persisted to the shared flag table.",
      preparatoryFlagBadge: "Preparatory flag only (no proposed route action)",
      previewActionDisabledHint: "Disabled in read-only preview mode (/flags/preview)",
      evaluateBtn: "Run Deterministic Evaluation",
      evaluating: "Evaluating...",
      maxHeadwayVar: "Max Headway Variance (%)",
      maxPeakDelay: "Max Mean Peak Delay (min)",
      minRouteComplaints: "Min Route Complaints (30d)",
      maxGpsAge: "Max GPS Feed Age (hours)",
      walkCatchment: "Stop Walk Catchment (m)",
      minEdgeComplaints: "Min Edge-Area Complaints (30d)",
      downloadMd: "Download Brief (MD)",
      downloadPdf: "Download Brief (PDF)",
      inspectSource: "Inspect source",
      revisionLabel: "Revision",
      loadRevisions: "Revision history",
      latestRevision: "Active",
      evidenceDrawerTitle: "Source Evidence",
      chunksLabel: "chunks",
      originalLabel: "Original",
      noteRequired: "Enter a planner rationale note before recording.",
      dispositionHeading: "Planner Disposition (Append-Only Audit Log)",
      statusLabel: "Review Disposition",
      notePlaceholder: "Record planner rationale for the append-only audit trail...",
      saveDisposition: "Record Disposition",
      analystReadOnlyNote:
        "Signed in as mobility_analyst (read-only). Submitting a disposition requires mobility_planner and returns HTTP 403.",
      noDisposition: "Pending Mobility Planner review.",
      statuses: {
        acknowledged: "Acknowledged",
        scheduled_for_review: "Scheduled for Review",
        needs_field_check: "Needs Field Check",
        dismissed: "Dismissed",
      },
      flagTypes: {
        headway_variance: "Headway Variance",
        peak_delay: "Peak Delay",
        complaint_surge: "Complaint Surge",
        insufficient_evidence: "Insufficient Evidence (GPS)",
        demand_mismatch: "Coverage Gap (demand_mismatch)",
        coverage_concern_demand_unknown: "Edge Coverage Gap (Demand Unknown)",
      },
    },
    profiles: {
      heading: "Deterministic Route Profiles (Synthetic Trafiku Urban Fixtures)",
      mapHeading: "Corridor & Walking Catchment Schematic (No Political Borders)",
      catchmentRadiusLabel: "Catchment radius",
      mapLegendPrefix: "Green squares: within stop catchment",
      mapLegendSuffix:
        "Amber squares: beyond walking catchment. Dashed corridor: stale GPS (Line 4). Straight-line Haversine municipal stop schematic only (zero political/national borders).",
      committeePacketPdf: "Committee Packet PDF",
      packetMd: "Packet MD",
      linePrefix: "Line",
      selectRoute: "Select route",
      scheduledHeadway: "Scheduled Headway",
      observedHeadway: "Observed Headway",
      headwayVariance: "Headway Variance",
      peakDelay: "Mean Peak Delay",
      gpsStatus: "GPS Telemetry Status",
      complaints30d: "Complaints (30d)",
      stopsHeading: "Recorded Stops & Coordinates",
      stopIdCol: "Stop ID",
      nameCol: "Name",
      coordsCol: "Coordinates (WGS84)",
      scopeCol: "Scope",
      snapshotDeltaHeading: "Period-over-Period Snapshot Delta",
      colLine: "Line",
      colStatusChange: "Status Change",
      colDeltaHeadway: "Delta Headway Var",
      colDeltaDelay: "Delta Peak Delay",
      colDeltaComplaints: "Delta 30d Complaints",
      suppressedShort: "<5 (suppressed)",
      complaintsHeading: "Complaints by Neighborhood",
      inJurisdiction: "Inside Pristina",
      outsideJurisdiction: "Outside Pristina Jurisdiction",
      insufficientEvidence: "Insufficient Evidence",
      sufficientData: "Sufficient Data",
    },
    feedback: {
      heading: "Resident Feedback Dashboard (Optional Feature)",
      optionalBadge: "Optional Feature • k >= 5 Small-Count Suppression",
      suppressionNotice:
        "Neighborhood-theme cells with fewer than 5 reports are suppressed (<5) to protect resident privacy.",
      suppressedCellsLabel: "Suppressed cells",
      neighborhoodCol: "Neighborhood",
      themeCol: "Feedback Theme",
      countCol: "Count (30d)",
      socialHeading: "Public Social-Media Sentiment (Synthetic Demo Only)",
      socialBadge: "synthetic_demo_only_requires_municipal_export_and_dpia",
    },
  },
};
