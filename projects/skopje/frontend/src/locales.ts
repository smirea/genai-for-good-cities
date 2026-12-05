// SPDX-License-Identifier: Apache-2.0
import type { ChatLabels } from "@genai-cities/genie-ui";

export type SkopjeLang = "mk" | "sq" | "en";

export interface SkopjeLocaleCopy {
  appTitle: string;
  appSubtitle: string;
  staffOnlyBadge: string;
  governanceBanner: string;
  roleLabel: string;
  langLabel: string;
  cadastreVersionLabel: string;
  downloadGeoJson: string;
  downloadObligationsGeoJson: string;
  downloadPriorityGeoJson: string;
  auditLogBtn: string;
  reconcileOutboxBtn: string;
  oidcPlaceholder: string;
  oidcSignInAction: string;
  close: string;
  chatLabels: ChatLabels;
  audit: {
    drawerTitle: string;
    recentEvents: string;
    colIndex: string;
    colTimestamp: string;
    colActor: string;
    colAction: string;
    colTarget: string;
  };
  tabs: {
    review: string;
    query: string;
    obligations: string;
    impact: string;
  };
  review: {
    extractTitle: string;
    extractHelp: string;
    permitNoLabel: string;
    authorityLabel: string;
    textLabel: string;
    fileLabel: string;
    dwgNotice: string;
    extractAndMatchBtn: string;
    loadSampleAmbiguous: string;
    loadSampleAlbanian: string;
    loadSampleOcr: string;
    demoDxfBtn: string;
    testDwgBtn: string;
    missingKo: string;
    chatIndexLabel: string;
    chatIndexStatuses: Record<string, string>;
    queueTitle: string;
    noProposals: string;
    sourceSnippetsTitle: string;
    redactionBadge: string;
    uncertaintyTitle: string;
    candidateParcelsTitle: string;
    cadastreActionsTitle: string;
    obligationActionsTitle: string;
    obligationExclusionNote: string;
    editKoLabel: string;
    editRedactedTextLabel: string;
    verifyPiiLabel: string;
    verifyOcrLabel: string;
    reviewerNoteLabel: string;
    saveEditBtn: string;
    approveBtn: string;
    rejectBtn: string;
    noActions: string;
  };
  query: {
    spatialTitle: string;
    spatialHelp: string;
    mapLegend: string;
    lonLabel: string;
    latLabel: string;
    radiusLabel: string;
    runRadiusBtn: string;
    askAboutSiteBtn: string;
    chatTitle: string;
    chatPlaceholder: string;
    chatFooter: string;
    suggestedPrompts: string[];
    nearbyTrees: string;
    nearbyZones: string;
    nearbyObligations: string;
    plannedTreesLabel: string;
  };
  obligations: {
    title: string;
    antiGreenwashBanner: string;
    filterAll: string;
    planned: string;
    executed: string;
    verified: string;
    overdue: string;
    markExecutedBtn: string;
    verifyIntoCadastreBtn: string;
    excludedTag: string;
    countedTag: string;
    colPermit: string;
    colMunicipality: string;
    colKoKp: string;
    colSpecies: string;
    colRequiredVerified: string;
    colDueDate: string;
    colStatus: string;
    colCadastreState: string;
    colChatIndex: string;
    colActions: string;
    remShort: string;
    fieldNotePlaceholder: string;
  };
  impact: {
    title: string;
    syntheticBadge: string;
    chartTitle: string;
    colMunicipality: string;
    colUhi: string;
    colCanopy: string;
    colActive: string;
    colRemoved: string;
    colUnfulfilled: string;
    colTier: string;
    overdueShort: string;
  };
  roles: Record<string, string>;
  footerNote: string;
}

export const SKOPJE_LOCALES: Record<SkopjeLang, SkopjeLocaleCopy> = {
  mk: {
    appTitle: "Скопје — AI Асистент за зелена инфраструктура",
    appSubtitle: "Интерен работен простор за Зелен катастар (ЈП Паркови и зеленило и Град Скопје)",
    staffOnlyBadge: "Само за овластен општински персонал (нема јавен портал во v1)",
    governanceBanner:
      "Интерен систем исклучиво за стручен персонал на ЈП Паркови и зеленило и Град Скопје. Задолжително е човечко одобрување пред запис во Зелениот катастар. Асистентот не носи одлуки за дозволи или инспекциски мерки.",
    roleLabel: "Улога (Dev режим)",
    langLabel: "Јазик",
    cadastreVersionLabel: "Верзија на катастар",
    downloadGeoJson: "Катастар GeoJSON",
    downloadObligationsGeoJson: "Обврски GeoJSON",
    downloadPriorityGeoJson: "Приоритети GeoJSON",
    auditLogBtn: "Ревизиски дневник",
    reconcileOutboxBtn: "Синхронизирај чат-индекс",
    oidcPlaceholder: "Keycloak OIDC Bearer JWT (продукција)",
    oidcSignInAction: "Пријава со OIDC Bearer",
    close: "Затвори",
    chatLabels: {
      queryRole: "Прашање",
      assistantRole: "GENIE.AI асистент",
      grounded: "Поткрепено",
      abstained: "Воздржано / Појаснување",
      retrieval: "Пребарување",
      mode: "Режим",
      translation: "Превод",
      trace: "Трага",
      ask: "Прашај",
      retrieving: "Пребарување...",
      sourceViewerLabel: "Преглед на изворни документи",
      originalLanguage: "Изворен јазик",
      englishSsot: "Англиски SSOT",
      original: "Оригинал",
      close: "Затвори",
      bandHigh: "висока",
      bandModerate: "умерена",
      bandLow: "ниска",
      bandNone: "нема",
    },
    audit: {
      drawerTitle: "Додавачки општински ревизиски дневник",
      recentEvents: "неодамнешни настани",
      colIndex: "#",
      colTimestamp: "Време",
      colActor: "Корисник",
      colAction: "Акција",
      colTarget: "Цел",
    },
    tabs: {
      review: "1. Екстракција и стручна ревизија",
      query: "2. Пребарување и просторен радиус",
      obligations: "3. Регистар на заменско садење",
      impact: "4. Кумулативен ефект и топлински острови",
    },
    review: {
      extractTitle: "Внес на одобрение, ДУП, предмер-пресметка или DXF",
      extractHelp:
        "Прикачете PDF, DOCX, XLSX или експериментален DXF, или вчитајте синтетичко одобрение. Личните податоци на инвеститорите (име, ЕМБГ) се анонимизираат пред складирање.",
      permitNoLabel: "Број на одобрение",
      authorityLabel: "Издавач",
      textLabel: "Текст на документ (или прикачи датотека подолу)",
      fileLabel: "Датотека (.pdf, .docx, .xlsx, .dxf)",
      dwgNotice: "DWG не е поддржан (GPL/комерцијални лиценци). Користете DXF или GeoJSON.",
      extractAndMatchBtn: "Екстрахирај и спореди со катастар",
      loadSampleAmbiguous: "Пример: двосмислена КП 1234/1 (без КО)",
      loadSampleAlbanian: "Пример: албанско одобрение (KK Çair 1)",
      loadSampleOcr: "Пример: ниска OCR доверба (<0.75)",
      demoDxfBtn: "Демо DXF (MIT ezdxf)",
      testDwgBtn: "Тест DWG -> 415 GPL блокада",
      missingKo: "Недостасува КО",
      chatIndexLabel: "Чат индекс",
      chatIndexStatuses: {
        indexed: "индексирано",
        retracted: "повлечено",
        pending_retry: "чека повторна синхронизација",
        not_applicable: "не се применува",
      },
      queueTitle: "Ред за стручна ревизија",
      noProposals: "Нема предлози во редот.",
      sourceSnippetsTitle: "Изворни извадоци и локатори (анонимизирано)",
      redactionBadge: "Лични податоци анонимизирани",
      uncertaintyTitle: "Ознаки за несигурност и блокирачки проверки",
      candidateParcelsTitle: "Кандидат парцели (изберете точна КО)",
      cadastreActionsTitle: "Предложени промени во официјален Зелен катастар (само извршени факти)",
      obligationActionsTitle: "Предложени обврски за заменско садење (НЕ влегуваат во катастар)",
      obligationExclusionNote: "Планираните садници се запишуваат само во Регистарот на обврски до теренска верификација.",
      editKoLabel: "Катастарска општина (КО)",
      editRedactedTextLabel: "Анонимизиран текст (отстранете лични податоци пред потврда)",
      verifyPiiLabel: "Потврдувам дека сите лични податоци се целосно анонимизирани",
      verifyOcrLabel: "Потврдувам рачна верификација на OCR полињата",
      reviewerNoteLabel: "Белешка на рецензент",
      saveEditBtn: "Зачувај измена и пресметај повторно",
      approveBtn: "Одобри и запиши во катастар",
      rejectBtn: "Одбиј предлог",
      noActions: "Нема предложени записи во оваа секција.",
    },
    query: {
      spatialTitle: "Детерминистичко пребарување по радиус (EPSG:32634 метри)",
      spatialHelp: "Внесете координати (WGS84) и радиус во метри за да ги најдете блиските дрвја, зелени зони и обврски.",
      mapLegend:
        "Зелени кругови: активни дрвја во катастар · Сиви кругови: отстранети · Зелени полигони: паркови/коридори · Портокалови ромбови: заменски обврски (надвор од катастар до верификација). Кликнете маркер за EPSG:32634 просторно пребарување.",
      lonLabel: "Должина (lon)",
      latLabel: "Ширина (lat)",
      radiusLabel: "Радиус (m)",
      runRadiusBtn: "Пребарај радиус",
      askAboutSiteBtn: "Прашај GENIE.AI за оваа локација",
      chatTitle: "GENIE.AI разговор (само одобрени документи: review_status_approved)",
      chatPlaceholder: "Поставете прашање за Зелениот катастар или заменското садење...",
      chatFooter: "Одговорите користат исклучиво одобрени записи (review_status_approved). Непрегледани одобренија никогаш не се индексираат.",
      suggestedPrompts: [
        "Какво заменско садење е планирано во Карпош?",
        "Кои обврски за заменско садење доцнат во Чаир?",
        "Како се пресметува DBH од обем на стебло и како се води липа наспроти платан?",
      ],
      nearbyTrees: "Активни/отстранети дрвја",
      nearbyZones: "Зелени зони",
      nearbyObligations: "Обврски за заменско садење",
      plannedTreesLabel: "Планирани садници (обврски)",
    },
    obligations: {
      title: "Регистар на заменско садење (одделен од официјалниот Зелен катастар)",
      antiGreenwashBanner:
        "Правило против гринвошинг: Планирано, извршено или задоцнето заменско садење НЕ се брои како активно дрво во официјалниот Зелен катастар сè додека овластен одобрувач не го верификува на терен.",
      filterAll: "Сите",
      planned: "Планирано",
      executed: "Извршено (чека верификација)",
      verified: "Верификувано во катастар",
      overdue: "Задоцнето",
      markExecutedBtn: "Означи како извршено",
      verifyIntoCadastreBtn: "Верификувај во Зелен катастар",
      excludedTag: "Надвор од официјален катастар",
      countedTag: "Запишано во официјален катастар",
      colPermit: "Одобрение",
      colMunicipality: "Општина",
      colKoKp: "КО / КП",
      colSpecies: "Вид",
      colRequiredVerified: "Задолжени / Верификувани",
      colDueDate: "Рок",
      colStatus: "Статус",
      colCadastreState: "Катастарски статус",
      colChatIndex: "Чат индекс",
      colActions: "Акции",
      remShort: "остануваат",
      fieldNotePlaceholder: "Теренска белешка",
    },
    impact: {
      title: "Преглед на кумулативен ефект и урбани топлински острови (10 општини на Град Скопје)",
      syntheticBadge: "synthetic_demo_layers — Синтетички демо слоеви до Фаза 2 општински GIS извоз",
      chartTitle: "Споредба по општина: Топлински остров (+°C) наспроти Биотопска покриеност (%)",
      colMunicipality: "Општина",
      colUhi: "Топлински остров (+°C)",
      colCanopy: "Крошни (%)",
      colActive: "Активни дрвја",
      colRemoved: "Исечени",
      colUnfulfilled: "Неисполнети обврски",
      colTier: "Приоритет",
      overdueShort: "задоцнети",
    },
    roles: {
      cadastre_approver: "Овластен одобрувач (cadastre_approver)",
      cadastre_reviewer: "Рецензент ЈП Паркови (cadastre_reviewer)",
      gis_planner: "GIS / Урбанизам (gis_planner)",
    },
    footerNote:
      "Синтетички демо податоци (SKP-TREE-*). Apache 2.0 GENIE.AI + OPEA систем. Без јавна апликација во v1.",
  },
  sq: {
    appTitle: "Shkup — Asistenti AI për Infrastrukturën e Gjelbër",
    appSubtitle: "Hapësirë e brendshme për Kadastrën e Gjelbër (NP Parqe dhe Gjelbërim / Qyteti i Shkupit)",
    staffOnlyBadge: "Vetëm për staf të autorizuar komunal (pa portal publik në v1)",
    governanceBanner:
      "Sistem i brendshëm vetëm për stafin e NP Parqe dhe Gjelbërim dhe Qytetit të Shkupit. Miratimi njerëzor është i detyrueshëm para çdo regjistrimi në Kadastrën e Gjelbër. Asistenti nuk merr vendime për leje apo sanksione.",
    roleLabel: "Roli (Modaliteti Dev)",
    langLabel: "Gjuha",
    cadastreVersionLabel: "Versioni i kadastrës",
    downloadGeoJson: "Kadastra GeoJSON",
    downloadObligationsGeoJson: "Detyrimet GeoJSON",
    downloadPriorityGeoJson: "Prioritetet GeoJSON",
    auditLogBtn: "Regjistri i auditimit",
    reconcileOutboxBtn: "Sinkronizo indeksin e bisedës",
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
      sourceViewerLabel: "Shikuesi i dokumenteve burimore",
      originalLanguage: "Gjuha origjinale",
      englishSsot: "Anglisht SSOT",
      original: "Origjinali",
      close: "Mbyll",
      bandHigh: "lartë",
      bandModerate: "mesatare",
      bandLow: "ulët",
      bandNone: "asnjë",
    },
    audit: {
      drawerTitle: "Regjistri shtesë komunal i auditimit",
      recentEvents: "ngjarje të fundit",
      colIndex: "#",
      colTimestamp: "Koha",
      colActor: "Përdoruesi",
      colAction: "Veprimi",
      colTarget: "Objekti",
    },
    tabs: {
      review: "1. Ekstraktimi dhe Rishikimi",
      query: "2. Kërkimi dhe Rrezja Hapësinore",
      obligations: "3. Regjistri i Mbjelljeve Kompensuese",
      impact: "4. Ndikimi Kumulativ dhe Nxehtësia Urbane",
    },
    review: {
      extractTitle: "Ngarko leje ndërtimi, PDU, paramasë ose DXF",
      extractHelp:
        "Ngarkoni PDF, DOCX, XLSX ose DXF eksperimental, ose zgjidhni një shembull sintetik. Të dhënat personale të investitorëve (emri, EMBG) redaktohen para ruajtjes.",
      permitNoLabel: "Numri i lejes",
      authorityLabel: "Autoriteti lëshues",
      textLabel: "Teksti i dokumentit (ose ngarkoni skedar më poshtë)",
      fileLabel: "Skedari (.pdf, .docx, .xlsx, .dxf)",
      dwgNotice: "DWG nuk mbështetet (licenca GPL/pronësore). Përdorni DXF ose GeoJSON.",
      extractAndMatchBtn: "Ekstrakto dhe përputh me kadastrën",
      loadSampleAmbiguous: "Shembull: PK 1234/1 e paqartë (pa KK)",
      loadSampleAlbanian: "Shembull: Leje në shqip (KK Çair 1)",
      loadSampleOcr: "Shembull: Besueshmëri e ulët OCR (<0.75)",
      demoDxfBtn: "Demo DXF (MIT ezdxf)",
      testDwgBtn: "Test DWG -> 415 bllokim GPL",
      missingKo: "Mungon KK",
      chatIndexLabel: "Indeksi i bisedës",
      chatIndexStatuses: {
        indexed: "i indeksuar",
        retracted: "i tërhequr",
        pending_retry: "në pritje të risinkronizimit",
        not_applicable: "nuk zbatohet",
      },
      queueTitle: "Radha e rishikimit nga ekspertët",
      noProposals: "Nuk ka propozime në radhë.",
      sourceSnippetsTitle: "Fragmentet burimore dhe lokatorët (të redaktuara)",
      redactionBadge: "Të dhënat personale të redaktuara",
      uncertaintyTitle: "Sinjalet e pasigurisë dhe kontrollet bllokuese",
      candidateParcelsTitle: "Parcelat kandidate (zgjidhni KK-në e saktë)",
      cadastreActionsTitle: "Ndryshimet e propozuara në Kadastrën Zyrtare (vetëm fakte të realizuara)",
      obligationActionsTitle: "Detyrimet për mbjellje kompensuese (NUK hyjnë në kadastër)",
      obligationExclusionNote: "Pemët e planifikuara regjistrohen vetëm në Regjistrin e Detyrimeve deri në verifikim në terren.",
      editKoLabel: "Komuna Kadastrale (KK / КО)",
      editRedactedTextLabel: "Teksti i redaktuar (hiqni të dhënat personale para konfirmimit)",
      verifyPiiLabel: "Konfirmoj që të gjitha të dhënat personale janë redaktuar plotësisht",
      verifyOcrLabel: "Konfirmoj verifikimin manual të fushave OCR",
      reviewerNoteLabel: "Shënimi i rishikuesit",
      saveEditBtn: "Ruaj ndryshimin dhe ripërputh",
      approveBtn: "Mirato dhe shkruaj në kadastër",
      rejectBtn: "Refuzo propozimin",
      noActions: "Nuk ka veprime të propozuara në këtë seksion.",
    },
    query: {
      spatialTitle: "Kërkim deterministik në rreze (EPSG:32634 metra)",
      spatialHelp: "Vendosni koordinatat (WGS84) dhe rrezen në metra për pemët, zonat e gjelbra dhe detyrimet pranë.",
      mapLegend:
        "Rrathë të gjelbër: pemë aktive zyrtare · Rrathë gri: të prera · Poligone të gjelbra: parqe/korridore · Rombe qelibari: detyrime kompensuese (jashtë kadastrës deri në verifikim). Klikoni një shënues për pyetje hapësinore EPSG:32634.",
      lonLabel: "Gjatësia (lon)",
      latLabel: "Gjerësia (lat)",
      radiusLabel: "Rrezja (m)",
      runRadiusBtn: "Kërko në rreze",
      askAboutSiteBtn: "Pyet GENIE.AI për këtë lokacion",
      chatTitle: "Biseda GENIE.AI (vetëm dokumente të miratuara: review_status_approved)",
      chatPlaceholder: "Bëni një pyetje mbi Kadastrën e Gjelbër ose mbjelljet kompensuese...",
      chatFooter: "Përgjigjet përdorin vetëm dokumente të rishikuara dhe të miratuara (review_status_approved).",
      suggestedPrompts: [
        "Çfarë mbjelljesh kompensuese vonohen në Çair?",
        "Çfarë mbjellje kompensuese është planifikuar në Karposh?",
        "Si llogaritet DBH nga perimetri i trungut dhe si dallohet bliri nga rrapi?",
      ],
      nearbyTrees: "Pemët në rreze",
      nearbyZones: "Zonat e gjelbra",
      nearbyObligations: "Detyrimet kompensuese",
      plannedTreesLabel: "Pemë të planifikuara (detyrime)",
    },
    obligations: {
      title: "Regjistri i Mbjelljeve Kompensuese (i ndarë nga Kadastra e Gjelbër)",
      antiGreenwashBanner:
        "Rregulli kundër greenwashing: Mbjelljet e planifikuara, të kryera ose të vonuara NUK numërohen si pemë aktive në Kadastrën Zyrtare derisa miratuesi t'i verifikojë në terren.",
      filterAll: "Të gjitha",
      planned: "E planifikuar",
      executed: "E kryer (pret verifikim)",
      verified: "E verifikuar në kadastër",
      overdue: "E vonuar",
      markExecutedBtn: "Shëno si e kryer",
      verifyIntoCadastreBtn: "Verifiko në Kadastrën e Gjelbër",
      excludedTag: "Jashtë kadastrës zyrtare",
      countedTag: "Regjistruar në kadastrën zyrtare",
      colPermit: "Leja",
      colMunicipality: "Komuna",
      colKoKp: "KK / PK",
      colSpecies: "Lloji",
      colRequiredVerified: "Të kërkuara / Të verifikuara",
      colDueDate: "Afati",
      colStatus: "Statusi",
      colCadastreState: "Gjendja në kadastër",
      colChatIndex: "Indeksi i bisedës",
      colActions: "Veprime",
      remShort: "mbetur",
      fieldNotePlaceholder: "Shënim në terren",
    },
    impact: {
      title: "Ndikimi Kumulativ dhe Ishulli i Nxehtësisë Urbane (10 komunat e Shkupit)",
      syntheticBadge: "synthetic_demo_layers — Shtresa sintetike demo në pritje të të dhënave GIS në Fazën 2",
      chartTitle: "Krahasimi sipas komunave: Nxehtësia urbane (+°C) kundrejt Mbulimit me kurora (%)",
      colMunicipality: "Komuna",
      colUhi: "Nxehtësia (+°C)",
      colCanopy: "Kurorat (%)",
      colActive: "Pemë aktive",
      colRemoved: "Të prera",
      colUnfulfilled: "Detyrime të paplotësuara",
      colTier: "Prioriteti",
      overdueShort: "të vonuara",
    },
    roles: {
      cadastre_approver: "Miratues i autorizuar (cadastre_approver)",
      cadastre_reviewer: "Rishikues NP Parqe (cadastre_reviewer)",
      gis_planner: "Planifikues GIS (gis_planner)",
    },
    footerNote:
      "Të dhëna sintetike demo (SKP-TREE-*). Platformë Apache 2.0 GENIE.AI + OPEA. Pa aplikacion publik në v1.",
  },
  en: {
    appTitle: "Skopje — Green Infrastructure AI Assistant",
    appSubtitle: "Internal Green Cadastre & Urban Forestry Workspace (PE Parks and Greenery / City of Skopje)",
    staffOnlyBadge: "Internal Municipal Staff Portal Only (No Public App in v1)",
    governanceBanner:
      "Strictly internal workspace for PE Parks and Greenery and City of Skopje GIS/planning staff. Authorized human approval is mandatory before any Green Cadastre commit. This assistant never issues permitting or enforcement decisions.",
    roleLabel: "Role (Dev Switcher)",
    langLabel: "Language",
    cadastreVersionLabel: "Cadastre Version",
    downloadGeoJson: "Cadastre GeoJSON",
    downloadObligationsGeoJson: "Obligations GeoJSON",
    downloadPriorityGeoJson: "Priority GeoJSON",
    auditLogBtn: "Audit Log",
    reconcileOutboxBtn: "Reconcile Chat Index",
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
    audit: {
      drawerTitle: "Append-Only Municipal Audit Log",
      recentEvents: "recent events",
      colIndex: "#",
      colTimestamp: "Timestamp",
      colActor: "Actor",
      colAction: "Action",
      colTarget: "Target",
    },
    tabs: {
      review: "1. Permit Extraction & Expert Review",
      query: "2. Cadastre Chat & Radius Lookup",
      obligations: "3. Planting Obligations Register",
      impact: "4. Cumulative Impact & Heat-Island",
    },
    review: {
      extractTitle: "Extract Permit, DUP, Bill of Quantities, or DXF",
      extractHelp:
        "Upload PDF, DOCX, XLSX, or experimental DXF, or load a synthetic sample permit. Private investor names and EMBG national IDs are redacted prior to storage.",
      permitNoLabel: "Permit Number",
      authorityLabel: "Issuing Authority",
      textLabel: "Document Text (or attach a file below)",
      fileLabel: "Upload File (.pdf, .docx, .xlsx, .dxf)",
      dwgNotice: "DWG is unsupported (GPL LibreDWG / proprietary ODA). Convert to DXF or GeoJSON.",
      extractAndMatchBtn: "Extract & Match Against Cadastre",
      loadSampleAmbiguous: "Sample: Ambiguous KP 1234/1 (Missing KO)",
      loadSampleAlbanian: "Sample: Albanian Permit (KK Çair 1)",
      loadSampleOcr: "Sample: Low-Confidence OCR (<0.75)",
      demoDxfBtn: "Demo DXF (MIT ezdxf)",
      testDwgBtn: "Test DWG -> 415 GPL Block",
      missingKo: "Missing KO",
      chatIndexLabel: "Chat index",
      chatIndexStatuses: {
        indexed: "indexed",
        retracted: "retracted",
        pending_retry: "pending_retry",
        not_applicable: "n/a",
      },
      queueTitle: "Expert Review Queue",
      noProposals: "No proposals in queue.",
      sourceSnippetsTitle: "Redacted Source Snippets & Exact Locators",
      redactionBadge: "Investor PII Redacted",
      uncertaintyTitle: "Uncertainty Flags & Approval Gates",
      candidateParcelsTitle: "Candidate Parcels (Pick Exact KO)",
      cadastreActionsTitle: "Proposed Official Green Cadastre Updates (Executed Facts Only)",
      obligationActionsTitle: "Proposed Compensatory Planting Obligations (Excluded from Cadastre)",
      obligationExclusionNote: "Planned replacement trees are written to the Obligations Register only until field-verified.",
      editKoLabel: "Cadastral Municipality (KO / КО)",
      editRedactedTextLabel: "Redacted Text (replace remaining personal data before confirming)",
      verifyPiiLabel: "Confirm all investor personal data is completely redacted",
      verifyOcrLabel: "Confirm manual verification of low-confidence OCR fields",
      reviewerNoteLabel: "Reviewer Note",
      saveEditBtn: "Save Edit & Re-Match",
      approveBtn: "Approve & Commit",
      rejectBtn: "Reject Proposal",
      noActions: "No proposed actions in this section.",
    },
    query: {
      spatialTitle: "Deterministic Metric Radius Lookup (EPSG:32634)",
      spatialHelp: "Enter WGS84 coordinates and search radius in meters to inspect nearby Cadastre trees, green zones, and obligations.",
      mapLegend:
        "Green circles: official active Cadastre trees · Gray circles: removed · Green polygons: parks/corridors · Amber diamonds: compensatory obligations (excluded from Cadastre until verified). Click any marker to run EPSG:32634 polygon-edge spatial query.",
      lonLabel: "Longitude (lon)",
      latLabel: "Latitude (lat)",
      radiusLabel: "Radius (m)",
      runRadiusBtn: "Run Radius Lookup",
      askAboutSiteBtn: "Ask GENIE.AI About This Site",
      chatTitle: "GENIE.AI Grounded Chat (Approved Corpus Only: review_status_approved)",
      chatPlaceholder: "Ask about approved Green Cadastre trees, species, or replacement obligations...",
      chatFooter: "Answers draw solely from reviewed and approved records (review_status_approved). Unreviewed permits never appear in chat.",
      suggestedPrompts: [
        "What replacement planting is planned or verified in Karposh?",
        "Which compensatory planting obligations are overdue in Chair (Çair)?",
        "How does trunk circumference convert to DBH and how is Tilia spp. distinguished from Platanus orientalis?",
      ],
      nearbyTrees: "Nearby Cadastre Trees",
      nearbyZones: "Nearby Green Zones",
      nearbyObligations: "Nearby Planting Obligations",
      plannedTreesLabel: "Planned Trees (Obligations)",
    },
    obligations: {
      title: "Compensatory Planting Obligations Register (Separated from Official Cadastre)",
      antiGreenwashBanner:
        "Anti-Greenwashing Rule: Planned, executed, and overdue obligations are NEVER counted as active trees in the official Green Cadastre until field-verified by an authorized approver.",
      filterAll: "All",
      planned: "Planned",
      executed: "Executed (Awaiting Verification)",
      verified: "Verified in Cadastre",
      overdue: "Overdue",
      markExecutedBtn: "Mark Executed",
      verifyIntoCadastreBtn: "Verify into Official Cadastre",
      excludedTag: "Excluded from Official Cadastre",
      countedTag: "Recorded in Official Cadastre",
      colPermit: "Permit",
      colMunicipality: "Municipality",
      colKoKp: "KO / KP",
      colSpecies: "Species",
      colRequiredVerified: "Required / Verified",
      colDueDate: "Due Date",
      colStatus: "Status",
      colCadastreState: "Cadastre State",
      colChatIndex: "Chat Index",
      colActions: "Actions",
      remShort: "rem",
      fieldNotePlaceholder: "Field note",
    },
    impact: {
      title: "10-Municipality Cumulative Impact & Urban Heat-Island Overview",
      syntheticBadge: "synthetic_demo_layers — Synthetic Demo Layers Pending Phase 2 Municipal GIS Data",
      chartTitle: "Municipality Comparison: Urban Heat Island (+°C) vs Biotope Canopy Coverage (%)",
      colMunicipality: "Municipality",
      colUhi: "UHI Delta (+°C)",
      colCanopy: "Canopy (%)",
      colActive: "Active Trees",
      colRemoved: "Removed",
      colUnfulfilled: "Unfulfilled Obligations",
      colTier: "Priority Tier",
      overdueShort: "overdue",
    },
    roles: {
      cadastre_approver: "Authorized Approver (cadastre_approver)",
      cadastre_reviewer: "PE Parks Reviewer (cadastre_reviewer)",
      gis_planner: "GIS / Planning Staff (gis_planner)",
    },
    footerNote:
      "Synthetic demo fixtures (SKP-TREE-*). Apache 2.0 GENIE.AI + OPEA stack. Strictly internal staff portal in v1.",
  },
};
