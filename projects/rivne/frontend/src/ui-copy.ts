// SPDX-License-Identifier: Apache-2.0
import type { ChatLabels } from "@genai-cities/genie-ui";
import type { RivneLocale } from "./locales.ts";
import type { PersonaId, ViewId } from "./types.ts";

interface Option {
  label: string;
  sub?: string;
}

export interface UiCopy {
  brand: string;
  brandSub: string;
  crumbRoot: string;
  nav: Record<ViewId, string>;
  navShort: Record<ViewId, string>;
  navLabel: string;
  menu: string;
  closeNav: string;
  skip: string;
  language: string;
  themeToDark: string;
  themeToLight: string;
  noticeLabel: string;
  more: string;
  less: string;
  anonymousPill: string;
  advisorPill: string;
  activeBuilding: string;
  noBuilding: string;
  noBuildingHint: string;
  session: string;
  anonymousName: string;
  anonymousRole: string;
  close: string;

  profileTitle: string;
  profileDesc: string;
  personasTitle: string;
  personasHint: string;
  personas: Record<PersonaId, { name: string; meta: string; action: string }>;
  intakeTitle: string;
  intakeHint: string;
  sectionBuilding: string;
  sectionEnergy: string;
  sectionResilience: string;
  sectionResilienceHint: string;
  sectionComfort: string;
  trackOptions: Record<string, Option>;
  legalFormOptions: Record<string, string>;
  buildingTypeOptions: Record<string, string>;
  heatingOptions: Record<string, string>;
  yes: string;
  no: string;
  statusTitle: string;
  ringPending: string;
  ringPendingHint: string;
  serverScore: string;
  tiersTitle: string;
  tierHints: Record<string, string>;
  fieldsCount: string;
  scopeTitle: string;
  privacyTitle: string;
  provenanceDesc: string;
  missingNone: string;
  optional: string;

  scenariosTitle: string;
  scenariosDesc: string;
  asOfShort: string;
  grantHint: string;
  rerun: string;
  running: string;
  kpiBaseline: string;
  kpiBaselineSub: string;
  kpiOwner: string;
  kpiOwnerSub: string;
  kpiMuni: string;
  kpiMuniSub: string;
  kpiCo2: string;
  kpiCo2Sub: string;
  resilienceOnly: string;
  heatTitle: string;
  heatDesc: string;
  before: string;
  after: string;
  remaining: string;
  rValues: string;
  window: string;
  paybackDesc: string;
  lifetime: string;
  notRecovered: string;
  yr: string;
  bandLegend: string;
  ownerSavings: string;
  muniSavings: string;
  financing: string;
  sources: string;
  measures: string;
  exportTitle: string;
  exportDesc: string;
  staleTitle: string;
  staleBody: string;
  staleConflictTitle: string;
  staleExport: string;
  emptyTitle: string;
  emptyBody: string;
  goProfile: string;
  runMeta: string;
  autonomyTitle: string;
  autonomyCover: string;
  autonomyNoOutage: string;
  hoursShort: string;
  grantApplied: string;
  catalogueStale: string;
  capexTitle: string;
  capexGross: string;
  capexNet: string;
  normFactor: string;
  dieselPerYear: string;
  catalogueShort: string;
  signOutShort: string;
  ringShort: string;

  chatTitle: string;
  chatDesc: string;
  catalogueOpen: string;
  catalogueTitle: string;
  catalogueAge: string;
  catalogueFresh: string;
  catalogueStaleTag: string;
  draftStatus: string;
  unitLabels: Record<string, string>;
  tariffsTitle: string;
  regulatedHeat: string;
  actualHeat: string;
  elecRes: string;
  elecSme: string;
  gasRes: string;
  gasCom: string;
  diesel: string;
  tariffGap: string;
  colMeasure: string;
  colCost: string;
  colUnit: string;
  colLife: string;
  colStandard: string;
  colProgramme: string;
  colForms: string;
  colShare: string;
  colNotes: string;
  excluded: string;
  applyDate: string;
  chatContext: string;
  chatContextNone: string;

  advisorTitle: string;
  advisorDesc: string;
  signInTitle: string;
  roleAdvisor: string;
  roleManager: string;
  devRole: string;
  oidcTitle: string;
  queueTitle: string;
  synthetic: string;
  selectProfileTitle: string;
  selectProfileBody: string;
  compareTitle: string;
  compareDesc: string;
  colUser: string;
  colAdvisor: string;
  colEffective: string;
  preserved: string;
  verifyTitle: string;
  verifyApplied: string;
  noAudit: string;
  runForVersion: string;
  openScenarios: string;
  latestRun: string;
  noRuns: string;
  versionConflict: string;

  profileCreated: string;
  runDone: string;
  downloadStarted: string;
  signedInAs: string;
  signedOut: string;
  scopeGuard: string;
  chatExtra: Partial<ChatLabels>;

  selectPlaceholder: string;
  districtHint: string;
  placeholders: Record<string, string>;
  privacyGuard: string;
  streetPiiError: string;
  smeScopeError: string;
  validationTitle: string;
  requestFailed: string;
  litresPerYear: string;
  kwhPerYear: string;
  kwhPerM2: string;
  tPerYear: string;
  units: { kwh: string; gcal: string; t: string; m2: string };
  annualHeat: string;
  dieselAnnual: string;
  kpiDiesel: string;
  kpiSystem: string;
  kpiSystemSub: string;
  kpiOwnerSubSme: string;
  heroOwner: string;
  heroMuni: string;
  heroAutonomy: string;
  heroAutonomySub: string;
  heroOwnerSub: string;
  heroMuniSub: string;
  heroNone: string;
  grantTitle: string;
  exportLabel: string;
  staleShort: string;
  noticeDetails: string[];
  geometrySynthetic: string;
}

export const UI_COPY: Record<RivneLocale, UiCopy> = {
  en: {
    brand: "Energy Advisory Studio",
    brandSub: "Rivne, Ukraine · Energy Efficiency Office",
    crumbRoot: "Energy Efficiency Office",
    nav: { profile: "Building Profile", scenarios: "Scenarios & Report", chat: "Advisory Chat", advisor: "Advisor Desk" },
    navShort: { profile: "Profile", scenarios: "Scenarios", chat: "Chat", advisor: "Advisor" },
    navLabel: "Workspace",
    menu: "Open navigation",
    closeNav: "Close navigation",
    skip: "Skip to content",
    language: "Language",
    themeToDark: "Switch to dark mode",
    themeToLight: "Switch to light mode",
    noticeLabel: "Not an energy audit",
    more: "More",
    less: "Less",
    anonymousPill: "Anonymous · capability token",
    advisorPill: "Advisor",
    activeBuilding: "Active building",
    noBuilding: "No profile yet",
    noBuildingHint: "Load a persona or submit the guided form.",
    session: "Session",
    anonymousName: "Anonymous resident",
    anonymousRole: "No login · capability token",
    close: "Close",

    profileTitle: "Building profile",
    profileDesc:
      "Describe a building in plain language or fill the guided form. Every field keeps its provenance tier, so advisors can verify values without overwriting what residents reported.",
    personasTitle: "Demo personas",
    personasHint: "One click builds the profile and runs live DBN scenarios.",
    personas: {
      andriy: { name: "Andriy", meta: "OSBB · panel block 1978 · 4,200 m²", action: "Build & run" },
      iryna: { name: "Iryna", meta: "SME bakery · outage resilience", action: "Build & run" },
      kindergarten: { name: "Kindergarten", meta: "Municipal · 2 floors · 1,450 m²", action: "Build & run" },
      olena: { name: "Olena", meta: "Energy Efficiency Office advisor", action: "Advisor mode" },
    },
    intakeTitle: "Describe the building",
    intakeHint: "Deterministic parser · Ukrainian or English · no LLM guesses",
    sectionBuilding: "Building",
    sectionEnergy: "Energy use",
    sectionResilience: "Outage resilience",
    sectionResilienceHint: "SME premises only. Never shown on any public or citywide map.",
    sectionComfort: "Comfort concerns",
    trackOptions: {
      residential_hoa: { label: "Residential HOA", sub: "ОСББ / ЖБК · MVP" },
      sme_premises: { label: "SME premises", sub: "Outage resilience" },
      municipal_building: { label: "Municipal building", sub: "Schools · kindergartens" },
    },
    legalFormOptions: {
      OSBB: "OSBB (registered HOA)",
      ZhBK: "ZhBK (housing cooperative)",
      SME: "SME",
      municipal: "Municipal",
      unregistered_hoa: "Unregistered HOA",
    },
    buildingTypeOptions: {
      panel_multi_apartment: "Panel multi-apartment",
      brick_multi_apartment: "Brick multi-apartment",
      bakery_premises: "SME bakery premises",
      retail_premises: "SME retail / office",
      kindergarten: "Municipal kindergarten",
      school: "Municipal school",
    },
    heatingOptions: {
      district_heating: "District heating",
      individual_gas: "Individual gas",
      electric: "Electric",
      solid_fuel: "Solid fuel",
      heat_pump: "Heat pump",
    },
    yes: "Yes",
    no: "No",
    statusTitle: "Profile status",
    ringPending: "Not submitted",
    ringPendingHint: "Completeness is scored by the server when the profile is created.",
    serverScore: "Server score",
    tiersTitle: "Provenance tiers",
    tierHints: {
      verified_municipal_record: "From a municipal register",
      advisor_verified: "Checked by an Office advisor",
      user_reported: "As entered by the resident",
      dated_reference_assumption: "Dated catalogue default",
    },
    fieldsCount: "fields",
    scopeTitle: "Scope boundary",
    privacyTitle: "Data minimisation",
    provenanceDesc: "Effective value, its tier, and the original resident value side by side.",
    missingNone: "No missing fields",
    optional: "optional",

    scenariosTitle: "Scenario comparison",
    scenariosDesc: "Deterministic engine with zero LLM arithmetic. Every figure comes with a low / mid / high band and traces to the dated catalogue.",
    asOfShort: "Catalogue as of",
    grantHint: "Indicative grant share",
    rerun: "Re-run scenarios",
    running: "Calculating…",
    kpiBaseline: "Baseline intensity",
    kpiBaselineSub: "Heated floor area basis",
    kpiOwner: "Best owner payback",
    kpiOwnerSub: "After grant · mid",
    kpiMuni: "Municipal fiscal payback",
    kpiMuniSub: "Actual heat cost · mid",
    kpiCo2: "Max CO₂ reduction",
    kpiCo2Sub: "Mid band",
    resilienceOnly: "Resilience value",
    heatTitle: "Heat demand reduction",
    heatDesc: "DBN V.2.6-31:2021 Zone I degree-day heat balance",
    before: "Before",
    after: "After",
    remaining: "Remaining demand",
    rValues: "Thermal resistance R (m²·K/W)",
    window: "Windows",
    paybackDesc: "Years to recover the investment. Bars span low → high; the dot is the mid estimate; the dashed line marks the measure lifetime.",
    lifetime: "Lifetime",
    notRecovered: "Not recovered within lifetime",
    yr: "yr",
    bandLegend: "Low · Mid · High",
    ownerSavings: "Owner savings (UAH/yr)",
    muniSavings: "Municipal savings (UAH/yr)",
    financing: "Eligible financing",
    sources: "Catalogue references",
    measures: "Measures",
    exportTitle: "Bilingual report",
    exportDesc: "Cyrillic-safe PDF, Markdown, or machine-readable JSON",
    staleTitle: "This report is out of date",
    staleBody: "The building profile changed after these scenarios were calculated (profile v{profile}, scenarios from v{runVersion}). Re-run the scenarios to export an up-to-date report, or export this one marked STALE.",
    staleConflictTitle: "Export paused: the report is out of date",
    staleExport: "Export marked STALE",
    emptyTitle: "No scenario run yet",
    emptyBody: "Create a building profile or load a persona to compute deterministic modernisation scenarios.",
    goProfile: "Go to building profile",
    runMeta: "Run {run} · profile v{version} · catalogue {catalogue}",
    autonomyTitle: "Outage autonomy",
    autonomyCover: "Covers {pct}% of a {hours} h/day outage",
    autonomyNoOutage: "Battery buffer for critical loads",
    hoursShort: "h",
    grantApplied: "grant",
    catalogueStale: "Catalogue freshness warning",
    capexTitle: "Investment (UAH)",
    capexGross: "Gross",
    capexNet: "After grant",
    normFactor: "Season normalisation",
    dieselPerYear: "L/yr diesel",
    catalogueShort: "Catalogue",
    signOutShort: "Sign out",
    ringShort: "complete",

    chatTitle: "Advisory chat",
    chatDesc: "Grounded answers on DBN, DSTU, Energodim, and ITP vs. CTP scope, with a numeric validator on every figure.",
    catalogueOpen: "Tariff & financing catalogue",
    catalogueTitle: "Dated reference catalogue",
    catalogueAge: "{days} of {max} days",
    catalogueFresh: "Fresh",
    catalogueStaleTag: "Stale",
    draftStatus: "Draft · pending Office validation",
    unitLabels: {
      "UAH/m2_facade": "UAH/m² facade",
      "UAH/m2_roof": "UAH/m² roof",
      "UAH/m2_window": "UAH/m² window",
      "UAH/m2_heated": "UAH/m² heated area",
      "UAH/kW_installed": "UAH/kW installed",
      "UAH/kWh_storage": "UAH/kWh storage",
      perKwh: "UAH/kWh",
      perM3: "UAH/m³",
      perLitre: "UAH/L",
      gcal: "1 Gcal",
      mwh: "MWh",
    },
    tariffsTitle: "Tariffs & conversions",
    regulatedHeat: "Regulated heat tariff",
    actualHeat: "Actual municipal heat cost",
    elecRes: "Electricity · residential",
    elecSme: "Electricity · SME",
    gasRes: "Gas · residential",
    gasCom: "Gas · commercial",
    diesel: "Diesel (low–high)",
    tariffGap: "The municipality covers {pct}% of the true heat cost, so the municipal fiscal payback differs from the owner's.",
    colMeasure: "Measure",
    colCost: "Unit cost · low / mid / high",
    colUnit: "Unit",
    colLife: "Life",
    colStandard: "Standard · limitations",
    colProgramme: "Programme",
    colForms: "Eligible forms",
    colShare: "Indicative share",
    colNotes: "Dated notes & limitations",
    excluded: "Excluded",
    applyDate: "Apply",
    chatContext: "Chat is grounded in profile {id} · v{version}",
    chatContextNone: "No profile attached; answers use the reference catalogue only",

    advisorTitle: "Advisor desk",
    advisorDesc: "Verify resident and SME inputs. Verification adds an advisor overlay; the resident’s original value is never overwritten, and every change creates a new profile version.",
    signInTitle: "Sign in to the advisor desk",
    roleAdvisor: "Olena · Advisor",
    roleManager: "Energy Manager",
    devRole: "Dev role",
    oidcTitle: "Production OIDC sign-in",
    queueTitle: "Profile queue",
    synthetic: "Synthetic",
    selectProfileTitle: "Select a profile",
    selectProfileBody: "Pick a building from the queue to compare reported and verified values.",
    compareTitle: "Field verification",
    compareDesc: "Resident value · advisor overlay · effective value",
    colUser: "Resident reported",
    colAdvisor: "Advisor verified",
    colEffective: "Effective",
    preserved: "preserved",
    verifyTitle: "Add verification",
    verifyApplied: "Verified “{field}” → v{version}. The original user value is preserved.",
    noAudit: "No advisor changes yet. The first verification creates v{next}.",
    runForVersion: "Run scenarios for v{version}",
    openScenarios: "Open scenarios",
    latestRun: "Latest run",
    noRuns: "No scenario runs yet",
    versionConflict: "Someone else updated this profile. The latest version has been reloaded.",

    profileCreated: "Profile {id} created · v{version}",
    runDone: "Run {run} ready · catalogue {catalogue}",
    downloadStarted: "Download started",
    signedInAs: "Signed in as {name}",
    signedOut: "Returned to anonymous public mode",
    scopeGuard: "Scope guardrail",
    chatExtra: {
      sources: "Sources",
      evidence: "Evidence",
      evidenceEmpty: "Cited passages appear here. Select a citation to read the source.",
      newChat: "New conversation",
      composerHint: "Enter to send · Shift+Enter for a new line",
      readerBoth: "Both",
      loadingSource: "Loading source…",
      citedPassage: "Cited passage",
      emptyTitle: "Ask about modernisation, standards, or financing",
      streaming: "Writing…",
    },
    selectPlaceholder: "Not specified",
    districtHint: "District only. Street names and house numbers are never stored.",
    placeholders: {
      construction_year: "e.g. 1978",
      floors: "e.g. 9",
      floor_area_m2: "e.g. 4200",
      annual_heating_gcal: "e.g. 540",
      annual_gas_m3: "e.g. 12000",
      annual_electricity_kwh: "e.g. 38000",
      heating_season_days_observed: "180 (standard season)",
      critical_load_kw: "e.g. 12",
      outage_hours_per_day: "e.g. 6",
      diesel_generator_litres_per_month: "e.g. 420",
    },
    privacyGuard: "Privacy guardrail",
    streetPiiError: "District accepts a district name only. Remove street names, house or flat numbers, and coordinates.",
    smeScopeError:
      "Industrial and production process audits, such as oven optimisation, are outside the municipal advisory scope. Turn off the process-audit switch to continue.",
    validationTitle: "Check the form",
    requestFailed: "Request failed",
    litresPerYear: "L/year",
    kwhPerYear: "kWh/year",
    kwhPerM2: "kWh/m²·yr",
    tPerYear: "t/yr",
    units: { kwh: "kWh", gcal: "Gcal", t: "t", m2: "m²" },
    annualHeat: "Annual heat (Gcal / MWh)",
    dieselAnnual: "Generator diesel",
    kpiDiesel: "Diesel baseline",
    kpiSystem: "System payback",
    kpiSystemSub: "Unsubsidized fuel & grid cost · mid",
    kpiOwnerSubSme: "After support · mid",
    heroOwner: "Fastest owner payback",
    heroMuni: "Fastest municipal payback",
    heroAutonomy: "Longest outage autonomy",
    heroAutonomySub: "Covers {pct}% of a {hours} h/day outage",
    heroOwnerSub: "After an indicative {grant}% grant · mid estimate",
    heroMuniSub: "At the actual municipal heat cost · mid estimate",
    heroNone: "Not recovered within any measure lifetime",
    grantTitle: "Grant sensitivity",
    exportLabel: "Export report",
    staleShort: "Out of date",
    geometrySynthetic: "Synthetic floor-area ratios (draft pending Energy Efficiency Office validation)",
    noticeDetails: [
      "Data minimisation: never enter a street name or house number. Outage and generator data never appear on a public or citywide map.",
      "Scope boundary: advice covers the building-owned ITP only. Municipal CTP substations belong to the utility and are excluded for ownership and wartime OPSEC reasons.",
    ],
  },
  uk: {
    brand: "Студія енергоконсультацій",
    brandSub: "Рівне, Україна · Офіс з енергоефективності",
    crumbRoot: "Офіс з енергоефективності",
    nav: { profile: "Профіль будівлі", scenarios: "Сценарії та звіт", chat: "Консультаційний чат", advisor: "Робоче місце радника" },
    navShort: { profile: "Профіль", scenarios: "Сценарії", chat: "Чат", advisor: "Радник" },
    navLabel: "Робочий простір",
    menu: "Відкрити навігацію",
    closeNav: "Закрити навігацію",
    skip: "Перейти до вмісту",
    language: "Мова",
    themeToDark: "Перемкнути на темну тему",
    themeToLight: "Перемкнути на світлу тему",
    noticeLabel: "Не є енергоаудитом",
    more: "Більше",
    less: "Менше",
    anonymousPill: "Анонімно · capability-токен",
    advisorPill: "Радник",
    activeBuilding: "Активна будівля",
    noBuilding: "Профілю ще немає",
    noBuildingHint: "Оберіть персону або заповніть форму.",
    session: "Сесія",
    anonymousName: "Анонімний мешканець",
    anonymousRole: "Без входу · capability-токен",
    close: "Закрити",

    profileTitle: "Профіль будівлі",
    profileDesc:
      "Опишіть будівлю звичайними словами або заповніть форму. Кожне поле зберігає рівень походження, тож радник може верифікувати значення, не перезаписуючи дані мешканців.",
    personasTitle: "Демо-персони",
    personasHint: "Один клік створює профіль і запускає розрахунок сценаріїв за ДБН.",
    personas: {
      andriy: { name: "Андрій", meta: "ОСББ · панельний будинок 1978 · 4 200 м²", action: "Розрахувати" },
      iryna: { name: "Ірина", meta: "Пекарня МСБ · стійкість до відключень", action: "Розрахувати" },
      kindergarten: { name: "Дитсадок", meta: "Комунальний · 2 поверхи · 1 450 м²", action: "Розрахувати" },
      olena: { name: "Олена", meta: "Радниця Офісу з енергоефективності", action: "Режим радника" },
    },
    intakeTitle: "Опишіть будівлю",
    intakeHint: "Детермінований розбір · українською чи англійською · без здогадок ШІ",
    sectionBuilding: "Будівля",
    sectionEnergy: "Енергоспоживання",
    sectionResilience: "Стійкість до відключень",
    sectionResilienceHint: "Лише для приміщень МСБ. Ніколи не відображається на публічних чи загальноміських картах.",
    sectionComfort: "Скарги на комфорт",
    trackOptions: {
      residential_hoa: { label: "Житловий будинок", sub: "ОСББ / ЖБК · MVP" },
      sme_premises: { label: "Приміщення МСБ", sub: "Стійкість до відключень" },
      municipal_building: { label: "Комунальна будівля", sub: "Школи · дитсадки" },
    },
    legalFormOptions: {
      OSBB: "ОСББ (зареєстроване)",
      ZhBK: "ЖБК (житловий кооператив)",
      SME: "МСБ",
      municipal: "Комунальна власність",
      unregistered_hoa: "Без ОСББ",
    },
    buildingTypeOptions: {
      panel_multi_apartment: "Панельний багатоквартирний",
      brick_multi_apartment: "Цегляний багатоквартирний",
      bakery_premises: "Пекарня МСБ",
      retail_premises: "Крамниця або офіс МСБ",
      kindergarten: "Комунальний дитсадок",
      school: "Комунальна школа",
    },
    heatingOptions: {
      district_heating: "Централізоване опалення",
      individual_gas: "Індивідуальне газове",
      electric: "Електричне",
      solid_fuel: "Твердопаливне",
      heat_pump: "Тепловий насос",
    },
    yes: "Так",
    no: "Ні",
    statusTitle: "Стан профілю",
    ringPending: "Не подано",
    ringPendingHint: "Повноту даних оцінює сервер під час створення профілю.",
    serverScore: "Оцінка сервера",
    tiersTitle: "Рівні походження",
    tierHints: {
      verified_municipal_record: "З муніципального реєстру",
      advisor_verified: "Перевірено радником Офісу",
      user_reported: "Як ввів мешканець",
      dated_reference_assumption: "Датоване значення каталогу",
    },
    fieldsCount: "полів",
    scopeTitle: "Межа компетенції",
    privacyTitle: "Мінімізація даних",
    provenanceDesc: "Чинне значення, його рівень походження та початкове значення мешканця поруч.",
    missingNone: "Усі поля заповнено",
    optional: "необов'язково",

    scenariosTitle: "Порівняння сценаріїв",
    scenariosDesc: "Детермінований розрахунок без арифметики ШІ. Кожна цифра має діапазон низький / середній / високий і посилання на датований каталог.",
    asOfShort: "Каталог станом на",
    grantHint: "Орієнтовна частка гранту",
    rerun: "Перерахувати сценарії",
    running: "Розрахунок…",
    kpiBaseline: "Базова питома потреба",
    kpiBaselineSub: "На опалювальну площу",
    kpiOwner: "Найкраща окупність власника",
    kpiOwnerSub: "Після гранту · сер.",
    kpiMuni: "Бюджетна окупність громади",
    kpiMuniSub: "Фактична вартість тепла · сер.",
    kpiCo2: "Макс. скорочення CO₂",
    kpiCo2Sub: "Середній діапазон",
    resilienceOnly: "Цінність стійкості",
    heatTitle: "Зниження потреби в теплі",
    heatDesc: "Тепловий баланс за градусо-добами, ДБН В.2.6-31:2021, зона I",
    before: "До",
    after: "Після",
    remaining: "Залишкова потреба",
    rValues: "Опір теплопередачі R (м²·К/Вт)",
    window: "Вікна",
    paybackDesc: "Роки до окупності інвестиції. Смуга — від низької до високої оцінки; точка — середня; пунктир — строк служби заходу.",
    lifetime: "Строк служби",
    notRecovered: "Не окуповується за строк служби",
    yr: "р.",
    bandLegend: "Низ. · Сер. · Вис.",
    ownerSavings: "Економія власника (грн/рік)",
    muniSavings: "Економія громади (грн/рік)",
    financing: "Доступне фінансування",
    sources: "Посилання каталогу",
    measures: "Заходи",
    exportTitle: "Двомовний звіт",
    exportDesc: "PDF з кирилицею, Markdown або машинний JSON",
    staleTitle: "Звіт застарів",
    staleBody: "Профіль будівлі змінився після розрахунку сценаріїв (профіль v{profile}, сценарії для v{runVersion}). Перерахуйте сценарії, щоб експортувати актуальний звіт, або експортуйте цей із позначкою STALE.",
    staleConflictTitle: "Експорт призупинено: звіт застарів",
    staleExport: "Експорт з позначкою STALE",
    emptyTitle: "Розрахунку ще немає",
    emptyBody: "Створіть профіль будівлі або оберіть персону, щоб отримати детерміновані сценарії модернізації.",
    goProfile: "До профілю будівлі",
    runMeta: "Розрахунок {run} · профіль v{version} · каталог {catalogue}",
    autonomyTitle: "Автономність під час відключень",
    autonomyCover: "Покриває {pct}% відключення {hours} год/добу",
    autonomyNoOutage: "Буфер живлення критичних навантажень",
    hoursShort: "год",
    grantApplied: "грант",
    catalogueStale: "Попередження про актуальність каталогу",
    capexTitle: "Інвестиції (грн)",
    capexGross: "Брутто",
    capexNet: "Після гранту",
    normFactor: "Нормалізація сезону",
    dieselPerYear: "л/рік дизелю",
    catalogueShort: "Каталог",
    signOutShort: "Вийти",
    ringShort: "повнота",

    chatTitle: "Консультаційний чат",
    chatDesc: "Відповіді лише з джерел щодо ДБН, ДСТУ, Енергодому та меж ІТП / ЦТП; валідатор перевіряє кожну цифру.",
    catalogueOpen: "Каталог тарифів і фінансування",
    catalogueTitle: "Датований довідковий каталог",
    catalogueAge: "{days} з {max} днів",
    catalogueFresh: "Актуальний",
    catalogueStaleTag: "Застарілий",
    draftStatus: "Проєкт · очікує валідації Офісу",
    unitLabels: {
      "UAH/m2_facade": "грн/м² фасаду",
      "UAH/m2_roof": "грн/м² покрівлі",
      "UAH/m2_window": "грн/м² вікон",
      "UAH/m2_heated": "грн/м² опалюваної площі",
      "UAH/kW_installed": "грн/кВт встановленої потужності",
      "UAH/kWh_storage": "грн/кВт·год ємності",
      perKwh: "грн/кВт·год",
      perM3: "грн/м³",
      perLitre: "грн/л",
      gcal: "1 Гкал",
      mwh: "МВт·год",
    },
    tariffsTitle: "Тарифи та коефіцієнти",
    regulatedHeat: "Регульований тариф на тепло",
    actualHeat: "Фактична вартість тепла для громади",
    elecRes: "Електроенергія · населення",
    elecSme: "Електроенергія · МСБ",
    gasRes: "Газ · населення",
    gasCom: "Газ · комерційний",
    diesel: "Дизель (мін.–макс.)",
    tariffGap: "Громада покриває {pct}% фактичної вартості тепла, тому бюджетна окупність відрізняється від окупності власника.",
    colMeasure: "Захід",
    colCost: "Питома вартість · низ. / сер. / вис.",
    colUnit: "Одиниця",
    colLife: "Строк",
    colStandard: "Норматив · обмеження",
    colProgramme: "Програма",
    colForms: "Правові форми",
    colShare: "Орієнтовна частка",
    colNotes: "Датовані примітки та обмеження",
    excluded: "Виключено",
    applyDate: "Застосувати",
    chatContext: "Чат спирається на профіль {id} · v{version}",
    chatContextNone: "Профіль не підключено; відповіді лише за довідковим каталогом",

    advisorTitle: "Робоче місце радника",
    advisorDesc: "Верифікуйте дані мешканців і МСБ. Верифікація додає шар радника; початкове значення мешканця ніколи не перезаписується, а кожна зміна створює нову версію профілю.",
    signInTitle: "Вхід до робочого місця радника",
    roleAdvisor: "Олена · Радниця",
    roleManager: "Енергоменеджер",
    devRole: "Роль (dev)",
    oidcTitle: "Продакшн-вхід через OIDC",
    queueTitle: "Черга профілів",
    synthetic: "Синтетичний",
    selectProfileTitle: "Оберіть профіль",
    selectProfileBody: "Виберіть будівлю з черги, щоб порівняти повідомлені та верифіковані значення.",
    compareTitle: "Верифікація полів",
    compareDesc: "Значення мешканця · шар радника · чинне значення",
    colUser: "Повідомив мешканець",
    colAdvisor: "Перевірив радник",
    colEffective: "Чинне",
    preserved: "збережено",
    verifyTitle: "Додати верифікацію",
    verifyApplied: "«{field}» верифіковано → v{version}. Початкове значення збережено.",
    noAudit: "Змін радника ще немає. Перша верифікація створить v{next}.",
    runForVersion: "Розрахувати сценарії для v{version}",
    openScenarios: "Відкрити сценарії",
    latestRun: "Останній розрахунок",
    noRuns: "Розрахунків ще немає",
    versionConflict: "Профіль щойно оновив інший користувач. Завантажено останню версію.",

    profileCreated: "Профіль {id} створено · v{version}",
    runDone: "Розрахунок {run} готовий · каталог {catalogue}",
    downloadStarted: "Завантаження розпочато",
    signedInAs: "Ви увійшли як {name}",
    signedOut: "Повернено до анонімного режиму",
    scopeGuard: "Обмеження сфери",
    chatExtra: {
      sources: "Джерела",
      evidence: "Докази",
      evidenceEmpty: "Тут з'являться цитовані уривки. Оберіть посилання, щоб прочитати джерело.",
      newChat: "Нова розмова",
      composerHint: "Enter — надіслати · Shift+Enter — новий рядок",
      readerBoth: "Обидва",
      loadingSource: "Завантаження джерела…",
      citedPassage: "Цитований уривок",
      emptyTitle: "Запитайте про модернізацію, норми чи фінансування",
      streaming: "Пишу…",
      translationNative: "Відповідь з джерел мовою оригіналу",
      translationOffline: "Показано англійською · модель перекладу офлайн",
      translationFailed: "Показано англійською · переклад недоступний",
      translationRefused: "Мова не ввімкнена",
    },
    selectPlaceholder: "Не вказано",
    districtHint: "Лише мікрорайон. Вулиці та номери будинків ніколи не зберігаються.",
    placeholders: {
      construction_year: "напр. 1978",
      floors: "напр. 9",
      floor_area_m2: "напр. 4200",
      annual_heating_gcal: "напр. 540",
      annual_gas_m3: "напр. 12000",
      annual_electricity_kwh: "напр. 38000",
      heating_season_days_observed: "180 (стандартний сезон)",
      critical_load_kw: "напр. 12",
      outage_hours_per_day: "напр. 6",
      diesel_generator_litres_per_month: "напр. 420",
    },
    privacyGuard: "Захист приватності",
    streetPiiError: "Поле «Мікрорайон» приймає лише назву району. Приберіть назву вулиці, номер будинку чи квартири та координати.",
    smeScopeError:
      "Аудит промислових і виробничих процесів, зокрема оптимізація печей, не входить до муніципальних консультацій. Вимкніть перемикач аудиту процесу, щоб продовжити.",
    validationTitle: "Перевірте форму",
    requestFailed: "Запит не виконано",
    litresPerYear: "л/рік",
    kwhPerYear: "кВт·год/рік",
    kwhPerM2: "кВт·год/м²·рік",
    tPerYear: "т/рік",
    units: { kwh: "кВт·год", gcal: "Гкал", t: "т", m2: "м²" },
    annualHeat: "Річне тепло (Гкал / МВт·год)",
    dieselAnnual: "Дизель генератора",
    kpiDiesel: "Базове споживання дизелю",
    kpiSystem: "Системна окупність",
    kpiSystemSub: "Несубсидоване паливо й мережа · сер.",
    kpiOwnerSubSme: "Після підтримки · сер.",
    heroOwner: "Найшвидша окупність для власника",
    heroMuni: "Найшвидша бюджетна окупність",
    heroAutonomy: "Найдовша автономність",
    heroAutonomySub: "Покриває {pct}% відключення {hours} год/добу",
    heroOwnerSub: "Після орієнтовного гранту {grant}% · середня оцінка",
    heroMuniSub: "За фактичною вартістю тепла для громади · середня оцінка",
    heroNone: "Не окуповується за строк служби жодного заходу",
    grantTitle: "Чутливість до гранту",
    exportLabel: "Експорт звіту",
    staleShort: "Застарів",
    geometrySynthetic: "Синтетичні співвідношення площ (проєкт до валідації Офісом з енергоефективності)",
    noticeDetails: [
      "Мінімізація даних: не вказуйте назву вулиці чи номер будинку. Дані про відключення та генератори ніколи не з'являються на публічних чи загальноміських картах.",
      "Межа компетенції: рекомендації стосуються лише будинкового ІТП. Муніципальні ЦТП належать теплопостачальному підприємству і виключені з міркувань власності та воєнної OPSEC.",
    ],
  },
};

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? `{${key}}`));
}
