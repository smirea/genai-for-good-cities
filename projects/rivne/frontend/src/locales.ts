// SPDX-License-Identifier: Apache-2.0
export type RivneLocale = "uk" | "en";

export interface RivneCopy {
  title: string;
  subtitle: string;
  disclaimerBanner: string;
  privacyNote: string;
  opsecCtpNotice: string;
  personaBarLabel: string;
  personaAndriy: string;
  personaIryna: string;
  personaOlena: string;
  modeAnonymous: string;
  modeAdvisor: string;
  tabs: {
    profile: string;
    scenarios: string;
    chat: string;
    advisor: string;
  };
  profile: {
    heading: string;
    trackLabel: string;
    legalFormLabel: string;
    districtLabel: string;
    districtPlaceholder: string;
    buildingTypeLabel: string;
    yearLabel: string;
    floorsLabel: string;
    areaLabel: string;
    heatingLabel: string;
    hasItpLabel: string;
    connectedCtpLabel: string;
    gcalLabel: string;
    gasLabel: string;
    elecLabel: string;
    seasonDaysLabel: string;
    criticalKwLabel: string;
    outageHoursLabel: string;
    dieselLitresLabel: string;
    smeProcessGuardLabel: string;
    comfortLabel: string;
    createBtn: string;
    createAndRunBtn: string;
    completenessLabel: string;
    missingFieldsLabel: string;
    provenanceHeading: string;
    capabilityIssued: string;
  };
  scenarios: {
    heading: string;
    noProfileHint: string;
    asOfLabel: string;
    includeGrantsLabel: string;
    runBtn: string;
    staleWarning: string;
    allowStaleExport: string;
    downloadPdf: string;
    downloadMd: string;
    downloadJson: string;
    grossCapex: string;
    netCapex: string;
    annualSavings: string;
    co2Cut: string;
    autonomy: string;
    ownerPaybackGross: string;
    ownerPaybackGrant: string;
    municipalPayback: string;
    baselineHeading: string;
  };
  chat: {
    heading: string;
    placeholder: string;
    footerNote: string;
    suggestedPrompts: string[];
    catalogueHeading: string;
    catalogueDateLabel: string;
    refreshCatalogueBtn: string;
    measuresHeading: string;
    financingHeading: string;
    conversionsHeading: string;
  };
  advisor: {
    heading: string;
    intro: string;
    signInOlena: string;
    signInManager: string;
    signOut: string;
    signedInAs: string;
    profilesHeading: string;
    refreshList: string;
    verifyHeading: string;
    selectField: string;
    verifiedValueLabel: string;
    noteLabel: string;
    notePlaceholder: string;
    submitPatch: string;
    auditTrailHeading: string;
    noAuthWarning: string;
  };
  comfortOptions: Record<string, string>;
  provenanceLabels: Record<string, string>;
  footerText: string;
}

export const LOCALES: Record<RivneLocale, RivneCopy> = {
  uk: {
    title: "Рівне — Енергетичний радник ШІ",
    subtitle: "Офіс з енергоефективності та декарбонізації Рівного · Попередня оцінка енергомодернізації та стійкості",
    disclaimerBanner:
      "Попередня орієнтовна оцінка — не замінює сертифікований енергоаудит (ДСТУ 9190:2022). Усі вартості та тарифи є датованими проєктними припущеннями, що підлягають валідації Офісом з енергоефективності.",
    privacyNote:
      "Мінімізація даних (OPSEC): точну вулицю та номер будинку вказувати не потрібно. Дані про відключення чи генератори ніколи не публікуються на загальноміській карті.",
    opsecCtpNotice:
      "Межа компетенції: система оцінює лише будинковий ІТП. Будь-які втручання в муніципальні ЦТП виключені з міркувань власності та безпеки критичної інфраструктури.",
    personaBarLabel: "Швидке завантаження сценарію:",
    personaAndriy: "Андрій (ОСББ, панельний будинок 1978 р.)",
    personaIryna: "Ірина (Пекарня МСБ + резерв на відключення)",
    personaOlena: "Олена (Радник Офісу · Асистований режим)",
    modeAnonymous: "Анонімний режим (токен доступу)",
    modeAdvisor: "Авторизований радник",
    tabs: {
      profile: "1. Профіль будівлі",
      scenarios: "2. Сценарії та PDF-звіт",
      chat: "3. Чат GENIE.AI і Каталог",
      advisor: "4. Панель радника",
    },
    profile: {
      heading: "Керований профіль будівлі (без обов'язкового входу)",
      trackLabel: "Напрям оцінки",
      legalFormLabel: "Правова форма",
      districtLabel: "Мікрорайон (необов'язково, без точної адреси)",
      districtPlaceholder: "Наприклад: Північний, Ювілейний, Боярка",
      buildingTypeLabel: "Тип будівлі",
      yearLabel: "Рік побудови",
      floorsLabel: "Кількість поверхів",
      areaLabel: "Опалювальна площа (м²)",
      heatingLabel: "Система опалення",
      hasItpLabel: "Будинок вже має власний ІТП",
      connectedCtpLabel: "Підключено через муніципальний ЦТП (лише для відображення обмеження)",
      gcalLabel: "Річне споживання тепла (Гкал/рік)",
      gasLabel: "Річне споживання газу (м³/рік)",
      elecLabel: "Річне споживання електроенергії (кВт·год/рік)",
      seasonDaysLabel: "Фактична тривалість опалювального сезону (діб, стандарт 180)",
      criticalKwLabel: "Критичне навантаження приміщення (кВт)",
      outageHoursLabel: "Середня тривалість відключень (год/добу)",
      dieselLitresLabel: "Витрата дизельного генератора (л/місяць)",
      smeProcessGuardLabel: "Включити аудит промислового виробничого процесу / печей (перевірка обмеження HTTP 422)",
      comfortLabel: "Скарги на мікроклімат та комфорт",
      createBtn: "Зберегти анонімний профіль",
      createAndRunBtn: "Створити профіль і розрахувати сценарії",
      completenessLabel: "Повнота даних",
      missingFieldsLabel: "Відсутні поля (заповнено датованими припущеннями де потрібно)",
      provenanceHeading: "Таблиця походження полів (4 рівні прозорості)",
      capabilityIssued: "Видано серверний capability-токен (діє для цього профілю без облікового запису)",
    },
    scenarios: {
      heading: "Детерміноване порівняння сценаріїв (нуль розрахунків через LLM)",
      noProfileHint: "Спочатку створіть профіль на вкладці «1. Профіль будівлі» або оберіть приклад Андрія чи Ірини.",
      asOfLabel: "Дата оцінки каталогу (as_of)",
      includeGrantsLabel: "Врахувати орієнтовне грантове співфінансування",
      runBtn: "Запустити детермінований розрахунок",
      staleWarning: "УВАГА: профіль було змінено після цього розрахунку. Експорт за замовчуванням поверне HTTP 409; перерахуйте сценарії.",
      allowStaleExport: "Експортувати застарілий звіт із позначкою STALE",
      downloadPdf: "Завантажити PDF (кирилиця)",
      downloadMd: "Завантажити Markdown (.md)",
      downloadJson: "Завантажити JSON",
      grossCapex: "Капітальні витрати (брутто, грн)",
      netCapex: "Після орієнтовного гранту (нетто, грн)",
      annualSavings: "Річна економія енергії (кВт·год / Гкал)",
      co2Cut: "Скорочення CO₂ (т/рік)",
      autonomy: "Автономність під час відключень (год)",
      ownerPaybackGross: "Окупність власника (без гранту)",
      ownerPaybackGrant: "Окупність власника (після гранту)",
      municipalPayback: "Муніципальна бюджетна окупність",
      baselineHeading: "Базове споживання та коефіцієнти перерахунку",
    },
    chat: {
      heading: "Довідковий чат GENIE.AI (ДБН, ДСТУ, Енергодім, ІТП/ЦТП)",
      placeholder: "Запитайте українською чи англійською (наприклад, про ДБН В.2.6-31 або Енергодім)...",
      footerNote:
        "Відповіді базуються лише на затверджених джерелах; валідатор числових посилань перевіряє цифри за каталогом і розрахунками.",
      suggestedPrompts: [
        "Чи відповідає утеплення стін вимогам ДБН В.2.6-31?",
        "Чим відрізняється участь ОСББ та ЖБК у програмі Енергодім?",
        "Чи можна модернізувати муніципальний ЦТП замість будинкового ІТП?",
        "Як оцінити перехід пекарні з дизельного генератора на СЕС + LFP?",
      ],
      catalogueHeading: "Датований довідковий каталог (статус: проєкт до валідації)",
      catalogueDateLabel: "Перевірити актуальність станом на дату",
      refreshCatalogueBtn: "Оновити каталог",
      measuresHeading: "Типові заходи модернізації",
      financingHeading: "Програми підтримки та фінансування (неупереджено, без комерційних банків)",
      conversionsHeading: "Коефіцієнти перерахунку та тарифи",
    },
    advisor: {
      heading: "Асистований режим радника (Офіс з енергоефективності Рівного)",
      intro:
        "Авторизований радник може перевірити профіль заявника та додати верифіковане значення (advisor_verified) без перезапису початкових даних користувача (user_reported).",
      signInOlena: "Увійти як Олена (energy_advisor)",
      signInManager: "Увійти як менеджер муніципальних будівель",
      signOut: "Вийти в анонімний режим",
      signedInAs: "Поточна сесія радника:",
      profilesHeading: "Доступні профілі (включаючи синтетичні приклади)",
      refreshList: "Оновити список",
      verifyHeading: "Верифікація поля (не перезаписує user_reported)",
      selectField: "Поле профілю",
      verifiedValueLabel: "Верифіковане значення",
      noteLabel: "Примітка радника (джерело перевірки)",
      notePlaceholder: "Наприклад: підтверджено за річною квитанцією теплопостачання",
      submitPatch: "Застосувати верифікацію (PATCH)",
      auditTrailHeading: "Журнал приміток радника",
      noAuthWarning: "Увійдіть як радник Олена або муніципальний енергоменеджер, щоб переглядати та верифікувати профілі.",
    },
    comfortOptions: {
      low_indoor_temperature: "Низька температура в приміщеннях",
      wall_dampness: "Сирість або промерзання стін",
      window_drafts: "Протяги через старі вікна",
      power_outages: "Часті відключення електроенергії",
    },
    provenanceLabels: {
      verified_municipal_record: "Перевірений муніципальний запис",
      user_reported: "Повідомлено користувачем",
      advisor_verified: "Верифіковано радником",
      dated_reference_assumption: "Датоване проєктне припущення",
    },
    footerText:
      "Apache-2.0 · GENIE.AI + OPEA · Рівне, Україна · Лише українська (uk) та англійська (en) локалі · Без брендів комерційних банків та підрядників.",
  },
  en: {
    title: "Rivne — Energy Advisory AI Assistant",
    subtitle: "Rivne Energy Efficiency Office & Office for Decarbonisation · Preliminary Building Modernization & Resilience",
    disclaimerBanner:
      "Preliminary indicative estimate only. Not a substitute for a certified energy audit under DSTU 9190:2022. All unit costs and tariffs are dated draft assumptions pending Rivne Energy Efficiency Office validation.",
    privacyNote:
      "Data minimization (OPSEC): exact street address is optional and omitted from reports. Outage or generator data is never aggregated into public citywide maps.",
    opsecCtpNotice:
      "Scope boundary: measures cover building-owned ITP substations only. Municipal CTP modifications are excluded due to utility ownership and wartime OPSEC.",
    personaBarLabel: "Quick-load demo persona:",
    personaAndriy: "Andriy (OSBB Panel Block, 1978)",
    personaIryna: "Iryna (SME Bakery + Outage Resilience)",
    personaOlena: "Olena (Authenticated Advisor Mode)",
    modeAnonymous: "Anonymous mode (capability token)",
    modeAdvisor: "Authenticated advisor",
    tabs: {
      profile: "1. Guided Building Profile",
      scenarios: "2. Scenarios & PDF Report",
      chat: "3. GENIE.AI Chat & Catalogue",
      advisor: "4. Assisted-Use Advisor",
    },
    profile: {
      heading: "Guided Building Profile (No Login Required for Residents / SMEs)",
      trackLabel: "Advisory track",
      legalFormLabel: "Legal form",
      districtLabel: "District (optional, no exact street address needed)",
      districtPlaceholder: "Example: Pivnichnyi, Yuvileinyi, Boiarka",
      buildingTypeLabel: "Building type",
      yearLabel: "Construction year",
      floorsLabel: "Number of floors",
      areaLabel: "Heated floor area (m²)",
      heatingLabel: "Heating system",
      hasItpLabel: "Building already has its own ITP",
      connectedCtpLabel: "Served via municipal CTP (for scope notice only)",
      gcalLabel: "Annual heating consumption (Gcal/yr)",
      gasLabel: "Annual natural gas consumption (m³/yr)",
      elecLabel: "Annual electricity consumption (kWh/yr)",
      seasonDaysLabel: "Observed heating season length (days, standard 180)",
      criticalKwLabel: "Premises critical load (kW)",
      outageHoursLabel: "Typical grid outage duration (hours/day)",
      dieselLitresLabel: "Diesel generator fuel burn (litres/month)",
      smeProcessGuardLabel: "Include industrial production / oven process audit (triggers HTTP 422 scope guardrail)",
      comfortLabel: "Indoor comfort and outage concerns",
      createBtn: "Save Anonymous Profile",
      createAndRunBtn: "Create Profile & Run Scenarios",
      completenessLabel: "Data completeness",
      missingFieldsLabel: "Missing fields (covered by dated reference assumptions where needed)",
      provenanceHeading: "Field Provenance Table (4 Transparency Tiers)",
      capabilityIssued: "Server capability token issued (secures this profile with no account barrier)",
    },
    scenarios: {
      heading: "Deterministic Scenario Comparison (Zero LLM Math)",
      noProfileHint: "Create a building profile in Tab 1 or load the Andriy / Iryna demo persona first.",
      asOfLabel: "Catalogue valuation date (as_of)",
      includeGrantsLabel: "Include indicative grant / co-financing",
      runBtn: "Run Deterministic Calculation",
      staleWarning: "WARNING: The profile was edited after this run. Report export returns HTTP 409 until you re-run scenarios.",
      allowStaleExport: "Export Stale Report with STALE Banner",
      downloadPdf: "Download PDF (Cyrillic)",
      downloadMd: "Download Markdown (.md)",
      downloadJson: "Download JSON",
      grossCapex: "Gross Capex (UAH, Low / Mid / High)",
      netCapex: "Net Capex After Grant (UAH)",
      annualSavings: "Annual Energy Savings (kWh / Gcal)",
      co2Cut: "CO₂ Reduction (tonnes/yr)",
      autonomy: "Outage Autonomy (hours)",
      ownerPaybackGross: "Owner Payback (Gross, Before Grant)",
      ownerPaybackGrant: "Owner Payback (After Grant)",
      municipalPayback: "Municipal Fiscal Payback (Actual Heat Cost)",
      baselineHeading: "Deterministic Baseline & Unit Conversions",
    },
    chat: {
      heading: "GENIE.AI Grounded Advisory Chat (DBN, DSTU, Energodim, ITP/CTP)",
      placeholder: "Ask in Ukrainian or English (for example about DBN V.2.6-31 or Energodim)...",
      footerNote:
        "Answers come only from retrieved municipal references. A numeric traceability validator flags figures that do not trace to the dated catalogue or an active scenario run.",
      suggestedPrompts: [
        "Does external wall insulation meet DBN V.2.6-31 requirements?",
        "How does Energodim eligibility differ between OSBB and ZhBK?",
        "Can our HOA modify a municipal CTP instead of installing an ITP?",
        "How is SME diesel generator fuel converted to kWh for LFP backup sizing?",
      ],
      catalogueHeading: "Dated Reference Catalogue (Draft Pending Office Validation)",
      catalogueDateLabel: "Check catalogue freshness as of date",
      refreshCatalogueBtn: "Refresh Catalogue",
      measuresHeading: "Typical Modernization Measures",
      financingHeading: "Financing Programmes (Impartial, Zero Commercial Bank Names)",
      conversionsHeading: "Unit Conversions & Tariffs",
    },
    advisor: {
      heading: "Assisted-Use Advisor Panel (Rivne Energy Efficiency Office)",
      intro:
        "Authenticated advisors verify resident or SME fields by appending an advisor_verified overlay without overwriting the original user_reported value.",
      signInOlena: "Sign in as Olena (energy_advisor)",
      signInManager: "Sign in as Municipal Energy Manager",
      signOut: "Return to Anonymous Public Mode",
      signedInAs: "Active advisor session:",
      profilesHeading: "Accessible Profiles (Including Synthetic Demo Fixtures)",
      refreshList: "Refresh List",
      verifyHeading: "Verify Field (Preserves Original user_reported Value)",
      selectField: "Profile field",
      verifiedValueLabel: "Verified value",
      noteLabel: "Advisor verification note",
      notePlaceholder: "Example: Verified from annual district heating utility statement",
      submitPatch: "Apply Advisor Verification (PATCH)",
      auditTrailHeading: "Advisor Verification Log",
      noAuthWarning: "Sign in as Olena (energy_advisor) or municipal_energy_manager to inspect and verify profiles.",
    },
    comfortOptions: {
      low_indoor_temperature: "Low indoor winter temperature",
      wall_dampness: "Wall dampness or condensation",
      window_drafts: "Drafts from old windows",
      power_outages: "Frequent wartime grid outages",
    },
    provenanceLabels: {
      verified_municipal_record: "Verified municipal record",
      user_reported: "User reported",
      advisor_verified: "Advisor verified",
      dated_reference_assumption: "Dated reference assumption",
    },
    footerText:
      "Apache-2.0 · GENIE.AI + OPEA · Rivne, Ukraine · Ukrainian (uk) and English (en) locales only · Impartial municipal advisory (no commercial bank or supplier endorsements).",
  },
};
