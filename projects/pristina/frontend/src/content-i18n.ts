// SPDX-License-Identifier: Apache-2.0
// Albanian and Serbian renderings of the synthetic fixture prose the backend serves in English (SSOT).
// English renders the backend string itself. Triggered-rule text is rebuilt from the flag's metrics in
// all three languages so the wording (and the ≥ / ≤ notation) reads alike whichever language is active.
import type { PristinaLocale } from "./locales.ts";
import type { RouteFlag, SocialItem } from "./types.ts";

type Translated = Record<Exclude<PristinaLocale, "en">, string>;

const ROUTE_SUMMARIES: Record<string, Translated> = {
  "1": {
    sq: "Boshti lindje-perëndim që lidh Bregun e Diellit, Ulpianën, Qendrën, Dardaninë dhe Emshirin me kufirin perëndimor komunal.",
    sr: "Осовина исток-запад која повезује Сунчани Брег, Улпијану, Центар, Дарданију и Емшир са западном општинском границом.",
  },
  "1A": {
    sq: "Linjë ekspres që shërben Qendrën dhe Stacionin e Autobusëve në Emshir, para se të dalë nga juridiksioni i Prishtinës drejt aeroportit.",
    sr: "Експресна линија која опслужује Центар и аутобуску станицу у Емширу пре изласка из надлежности Приштине ка аеродрому.",
  },
  "3": {
    sq: "Korridor veri-jug me kërkesë të lartë që shërben Mati 1, Ulpianën, Qendrën dhe kryqëzimin e Unazës së Veternikut.",
    sr: "Коридор север-југ са великом потражњом који опслужује Мати 1, Улпијану, Центар и раскрсницу обилазнице у Ветернику.",
  },
  "3B": {
    sq: "Linjë ushqyese banimi në veri që lidh Kodrën e Trimave përmes Qendrës me Dardaninë.",
    sr: "Северна стамбена линија која повезује Врањевац преко Центра са Дарданијом.",
  },
  "3C": {
    sq: "Lidhje ndërqytetëse që shërben Bregun e Diellit, Dardaninë dhe Kalabrinë veriore.",
    sr: "Попречна градска веза која опслужује Сунчани Брег, Дарданију и северну Калабрију.",
  },
  "4": {
    sq: "Korridor kodrinor që shërben Matiqanin, hyrjen e Parkut të Gërmisë, Qendrën dhe Arbërinë.",
    sr: "Брдски коридор који опслужује Матичане, улаз у парк Гермија, Центар и Драгодан.",
  },
  "7C": {
    sq: "Shpërndarës i qendrës që lidh Emshirin, Dardaninë, Ulpianën dhe Qendrën me intervale të qëndrueshme të vëzhguara.",
    sr: "Градска дистрибутивна линија која повезује Емшир, Дарданију, Улпијану и Центар са стабилним измереним интервалима.",
  },
};

const JURISDICTION_NOTES: Record<string, Translated> = {
  "1": {
    sq: "Fushë Kosova është komunë fqinje e veçantë; statistikat komunale të transportit të Prishtinës vlejnë vetëm për stacionet dhe segmentet brenda juridiksionit të Prishtinës.",
    sr: "Косово Поље је посебна суседна општина; општинска статистика превоза Приштине односи се само на стајалишта и деонице унутар надлежности Приштине.",
  },
  "1A": {
    sq: "Numrat e performancës komunale të Prishtinës mbulojnë vetëm stacionet e Qendrës dhe Emshirit brenda juridiksionit të Prishtinës.",
    sr: "Општински показатељи учинка Приштине обухватају само стајалишта Центар и Емшир унутар надлежности Приштине.",
  },
};

const UNDERREPORTING: Translated = {
  sq: "Kanalet digjitale të ankesave nënpërfaqësojnë sistematikisht udhëtarët e moshuar, familjet me të ardhura të ulëta, banorët që flasin gjuhë të pakicave dhe ata pa qasje të besueshme në telefon të mençur. Numri i ulët i ankesave nuk konfirmon kurrë mbulim të mjaftueshëm të transportit.",
  sr: "Дигитални канали пријава систематски недовољно обухватају старије путнике, домаћинства са нижим приходима, становнике који говоре мањинске језике и оне без поузданог приступа паметном телефону. Мали број пријава никада не потврђује довољну покривеност превозом.",
};

const SOCIAL_CAVEAT: Translated = {
  sq: "Vetëm të dhëna sintetike demonstruese. Përdorimi real komunal kërkon marrëveshje të miratuar për eksportin e të dhënave komunale dhe Vlerësim të përfunduar të Ndikimit në Mbrojtjen e të Dhënave (DPIA).",
  sr: "Само синтетички демонстрациони подаци. Стварна општинска употреба захтева одобрен споразум о извозу општинских података и спроведену процену утицаја на заштиту података (DPIA).",
};

const SOCIAL_ITEMS: Record<string, Record<Exclude<PristinaLocale, "en">, Omit<SocialItem, "mention_band">>> = {
  "Walkable bus stop access for new residential blocks": {
    sq: {
      corridor_or_area: "Veternik — Zona e Re Jugore",
      topic: "Qasje në këmbë te stacionet për blloqet e reja të banimit",
      tone_summary: "Shqetësim i përsëritur i udhëtarëve për ecje 15-minutëshe përpjetë deri te kryqëzimi i Unazës së Veternikut.",
    },
    sr: {
      corridor_or_area: "Ветерник — Јужна стамбена зона",
      topic: "Пешачки приступ стајалиштима за нове стамбене блокове",
      tone_summary: "Понављана забринутост путника због 15-минутног хода узбрдо до раскрснице обилазнице у Ветернику.",
    },
  },
  "Morning peak bunching and travel-time unpredictability": {
    sq: {
      corridor_or_area: "Linja 3 (Mati 1 — Ulpiana — Veternik)",
      topic: "Grumbullimi i autobusëve në pikun e mëngjesit dhe kohë udhëtimi e paparashikueshme",
      tone_summary: "Raportime të shpeshta të udhëtarëve për hapësira të parregullta mes autobusëve ndërmjet 07:30 dhe 09:00.",
    },
    sr: {
      corridor_or_area: "Линија 3 (Мати 1 — Улпијана — Ветерник)",
      topic: "Груписање аутобуса у јутарњем шпицу и непредвидиво време путовања",
      tone_summary: "Честе пријаве путника о неравномерном размаку између 07:30 и 09:00.",
    },
  },
  "Peak-hour crowding on Line 1 and Line 3C departures": {
    sq: {
      corridor_or_area: "Bregu i Diellit",
      topic: "Mbingarkesë në orët e pikut në nisjet e Linjës 1 dhe Linjës 3C",
      tone_summary: "Udhëtarët vërejnë autobusë të mbushur gjatë pikut të mëngjesit universitar.",
    },
    sr: {
      corridor_or_area: "Сунчани Брег",
      topic: "Гужва у шпицу на поласцима Линије 1 и Линије 3Ц",
      tone_summary: "Путници примећују пуне аутобусе током јутарњег универзитетског шпица.",
    },
  },
};

const MENTION_BANDS: Record<string, Translated> = {
  High: { sq: "E lartë", sr: "Висок" },
  "Medium-High": { sq: "Mesatare-e lartë", sr: "Средње висок" },
  Medium: { sq: "Mesatare", sr: "Средњи" },
};

const MENTION_BAND_SUFFIX: Record<PristinaLocale, string> = {
  en: "synthetic cluster",
  sq: "grup sintetik",
  sr: "синтетичка група",
};

const PLACE_NAMES: Record<string, Translated> = {
  Veternik: { sq: "Veternik", sr: "Ветерник" },
  "Ulpiana / Ulpijana": { sq: "Ulpiana", sr: "Улпијана" },
  "Mati 1": { sq: "Mati 1", sr: "Мати 1" },
  "Qendra / Centar": { sq: "Qendra", sr: "Центар" },
  Emshir: { sq: "Emshir", sr: "Емшир" },
  "Matiqan / Matičane": { sq: "Matiqan", sr: "Матичане" },
  "Arbëria / Dragodan": { sq: "Arbëria", sr: "Драгодан" },
  "Kodra e Trimave": { sq: "Kodra e Trimave", sr: "Врањевац" },
  "Dardania / Dardanija": { sq: "Dardania", sr: "Дарданија" },
  Kalabria: { sq: "Kalabria", sr: "Калабрија" },
  "Bregu i Diellit / Sunčani Breg": { sq: "Bregu i Diellit", sr: "Сунчани Брег" },
};

const FEEDBACK_NEIGHBORHOODS: Record<string, Translated> = {
  veternik_south: { sq: "Veternik (zgjerimi jugor)", sr: "Ветерник (јужно проширење)" },
  mati_2_east: { sq: "Mati 2 (zgjerimi lindor)", sr: "Мати 2 (источно ширење)" },
  kalabria_sw: { sq: "Kalabria (jugperëndim)", sr: "Калабрија (југозапад)" },
  bregu_i_diellit: { sq: "Bregu i Diellit", sr: "Сунчани Брег" },
  ulpiana: { sq: "Ulpiana", sr: "Улпијана" },
  dardania: { sq: "Dardania", sr: "Дарданија" },
  arberia_dragodan: { sq: "Arbëria", sr: "Драгодан" },
  emshir: { sq: "Emshir", sr: "Емшир" },
  germia: { sq: "Gërmia", sr: "Гермија" },
};

const GROWTH_NOTES: Record<string, Translated> = {
  veternik_south: {
    sq: "Zonë banimi jugore në rritje të shpejtë, mbi 500 m ecje nga stacioni më i afërt i Linjës 3.",
    sr: "Јужна стамбена зона у брзом расту, више од 500 м хода од најближег стајалишта Линије 3.",
  },
  mati_2_east: {
    sq: "Ndërtim i shpejtë shumëkatësh në juglindje të Matiqanit, me ecje të gjatë deri te stacionet ekzistuese.",
    sr: "Брза вишеспратна стамбена изградња југоисточно од Матичана, са дугим ходом до постојећих стајалишта.",
  },
  kalabria_sw: {
    sq: "Zonë banimi jugperëndimore në zgjerim, mbi 500 m ecje deri te stacioni Kalabria Veri.",
    sr: "Југозападна стамбена зона у ширењу, више од 500 м хода до стајалишта Калабрија — северни улаз.",
  },
  bregu_i_diellit: {
    sq: "Lagje e konsoliduar me dendësi të lartë, e shërbyer drejtpërdrejt nga stacionet e Linjës 1 dhe 3C.",
    sr: "Устаљено насеље велике густине које директно опслужују стајалишта Линије 1 и 3Ц.",
  },
  arberia_dragodan: {
    sq: "Lagje banimi kodrinore e shërbyer nga Linja 4 brenda rrezes 200 m.",
    sr: "Брдско стамбено насеље које Линија 4 опслужује унутар радијуса од 200 м.",
  },
  ulpiana: {
    sq: "Lagje qendrore me mbulim të dendur stacionesh përgjatë Linjës 1, 3 dhe 7C.",
    sr: "Централно насеље са густом мрежом стајалишта дуж Линија 1, 3 и 7Ц.",
  },
  dardania: {
    sq: "Lagje e konsoliduar brenda 150 m nga stacionet e Linjës 1, 3B, 3C dhe 7C.",
    sr: "Устаљено насеље на мање од 150 м од стајалишта Линија 1, 3Б, 3Ц и 7Ц.",
  },
};

function pick(table: Record<string, Translated>, key: string, locale: PristinaLocale, english: string): string {
  if (locale === "en") return english;
  return table[key]?.[locale] ?? english;
}

export function routeSummary(routeId: string, locale: PristinaLocale, english: string): string {
  return pick(ROUTE_SUMMARIES, routeId, locale, english);
}

export function jurisdictionNote(routeId: string, locale: PristinaLocale, english: string): string {
  return pick(JURISDICTION_NOTES, routeId, locale, english);
}

export function underreportingCaveat(locale: PristinaLocale, english: string): string {
  return locale === "en" ? english : UNDERREPORTING[locale];
}

export function socialCaveat(locale: PristinaLocale, english: string): string {
  return locale === "en" ? english : SOCIAL_CAVEAT[locale];
}

export function placeName(label: string, locale: PristinaLocale): string {
  return pick(PLACE_NAMES, label, locale, label);
}

export function feedbackNeighborhood(id: string, locale: PristinaLocale, english: string): string {
  return pick(FEEDBACK_NEIGHBORHOODS, id, locale, english);
}

export function growthNote(id: string, locale: PristinaLocale, english: string): string {
  return pick(GROWTH_NOTES, id, locale, english);
}

export function socialItem(item: SocialItem, locale: PristinaLocale): SocialItem {
  const band = item.mention_band.replace(/\s*\(.*\)\s*$/, "").trim();
  const bandText = locale === "en" ? band : (MENTION_BANDS[band]?.[locale] ?? band);
  const mention_band = `${bandText} · ${MENTION_BAND_SUFFIX[locale]}`;
  if (locale === "en") return { ...item, mention_band };
  const localized = SOCIAL_ITEMS[item.topic]?.[locale];
  return localized ? { ...localized, mention_band } : { ...item, mention_band };
}

type RuleUnits = { h: string; min: string; m: string };

const RULES: Record<PristinaLocale, Record<string, (m: Record<string, string>) => string>> = {
  en: {
    insufficient_evidence: (m) =>
      `GPS telemetry is stale or incomplete (age ${m.age}, coverage ${m.coverage}%) against placeholder limits (≤ ${m.maxAge}, ≥ ${m.minCoverage}% coverage). The line cannot be marked clean.`,
    headway_variance: (m) =>
      `Observed headway variance ${m.variance}% (scheduled ${m.scheduled}, observed ${m.observed}) is at or above the placeholder threshold of ${m.maxVariance}%.`,
    peak_delay: (m) => `Mean peak delay ${m.delay} is at or above the placeholder threshold of ${m.maxDelay}.`,
    complaint_surge: (m) => `30-day resident complaints (${m.complaints}) are at or above the placeholder threshold (${m.minComplaints}).`,
    demand_mismatch: (m) =>
      `This edge neighborhood logged ${m.complaints} access complaints in 30 days (≥ ${m.minComplaints}) and the nearest Pristina stop is ${m.distance} away (> ${m.radius} straight-line catchment).`,
    coverage_concern_demand_unknown: (m) =>
      `The nearest Pristina stop is ${m.distance} away (> ${m.radius} straight-line catchment). Digital complaints (${m.complaints}) are below the placeholder volume threshold (${m.minComplaints}); low digital complaint volume never confirms adequate coverage.`,
  },
  sq: {
    insufficient_evidence: (m) =>
      `Telemetria GPS është e vjetruar ose e paplotë (mosha ${m.age}, mbulimi ${m.coverage}%) kundrejt kufijve vendmbajtës (≤ ${m.maxAge}, mbulim ≥ ${m.minCoverage}%). Linja nuk mund të shënohet si pa probleme.`,
    headway_variance: (m) =>
      `Varianca e vëzhguar e intervalit ${m.variance}% (i planifikuar ${m.scheduled}, i vëzhguar ${m.observed}) arrin ose tejkalon kufirin vendmbajtës prej ${m.maxVariance}%.`,
    peak_delay: (m) => `Vonesa mesatare në pik ${m.delay} arrin ose tejkalon kufirin vendmbajtës prej ${m.maxDelay}.`,
    complaint_surge: (m) => `Ankesat e banorëve për 30 ditë (${m.complaints}) arrijnë ose tejkalojnë kufirin vendmbajtës (${m.minComplaints}).`,
    demand_mismatch: (m) =>
      `Kjo lagje periferike regjistroi ${m.complaints} ankesa për qasje në 30 ditë (≥ ${m.minComplaints}) dhe stacioni më i afërt i Prishtinës është ${m.distance} larg (> rrezja ${m.radius} në vijë të drejtë).`,
    coverage_concern_demand_unknown: (m) =>
      `Stacioni më i afërt i Prishtinës është ${m.distance} larg (> rrezja ${m.radius} në vijë të drejtë). Ankesat digjitale (${m.complaints}) janë nën kufirin vendmbajtës të vëllimit (${m.minComplaints}); numri i ulët i ankesave digjitale nuk konfirmon kurrë mbulim të mjaftueshëm.`,
  },
  sr: {
    insufficient_evidence: (m) =>
      `GPS телеметрија је застарела или непотпуна (старост ${m.age}, покривеност ${m.coverage}%) у односу на привремене границе (≤ ${m.maxAge}, покривеност ≥ ${m.minCoverage}%). Линија се не може означити као уредна.`,
    headway_variance: (m) =>
      `Измерено одступање интервала од ${m.variance}% (планирано ${m.scheduled}, измерено ${m.observed}) достиже или прелази привремени праг од ${m.maxVariance}%.`,
    peak_delay: (m) => `Просечно кашњење у шпицу од ${m.delay} достиже или прелази привремени праг од ${m.maxDelay}.`,
    complaint_surge: (m) => `Пријаве грађана за 30 дана (${m.complaints}) достижу или прелазе привремени праг (${m.minComplaints}).`,
    demand_mismatch: (m) =>
      `Ово рубно насеље забележило је ${m.complaints} пријава о приступу за 30 дана (≥ ${m.minComplaints}), а најближе стајалиште у Приштини удаљено је ${m.distance} (> радијус од ${m.radius} у правој линији).`,
    coverage_concern_demand_unknown: (m) =>
      `Најближе стајалиште у Приштини удаљено је ${m.distance} (> радијус од ${m.radius} у правој линији). Дигиталне пријаве (${m.complaints}) су испод привременог прага обима (${m.minComplaints}); мали број дигиталних пријава никада не потврђује довољну покривеност.`,
  },
};

function numText(v: unknown, digits = 1): string {
  if (typeof v !== "number" || !Number.isFinite(v)) return typeof v === "string" ? v : "—";
  return Number(v.toFixed(digits)).toString();
}

function complaintText(v: unknown, k: unknown, locale: PristinaLocale): string {
  if (typeof v === "number") return String(v);
  const floor = typeof k === "number" ? k : 5;
  const suppressed = { en: "suppressed", sq: "e shtypur", sr: "потиснуто" }[locale];
  return `<${floor} (${suppressed})`;
}

export function triggeredRule(flag: RouteFlag, locale: PristinaLocale, units: RuleUnits): string {
  const render = RULES[locale][flag.flag_type];
  if (!render) return flag.triggered_rule;
  const m = flag.metrics;
  const withUnit = (v: unknown, unit: string, digits = 1) => {
    const text = numText(v, digits);
    return text === "—" ? text : `${text} ${unit}`;
  };
  const missing = { en: "missing", sq: "mungon", sr: "недостаје" }[locale];
  return render({
    age: typeof m.gps_age_hours === "number" ? withUnit(m.gps_age_hours, units.h) : missing,
    coverage: numText(m.gps_coverage_pct),
    maxAge: withUnit(m.max_gps_age_hours, units.h),
    minCoverage: numText(m.min_gps_coverage_pct),
    variance: numText(m.headway_variance_pct),
    scheduled: withUnit(m.scheduled_headway_min, units.min),
    observed: withUnit(m.observed_headway_min, units.min),
    maxVariance: numText(m.threshold_max_headway_variance_pct),
    delay: withUnit(m.mean_peak_delay_min, units.min),
    maxDelay: withUnit(m.threshold_max_peak_delay_min, units.min),
    complaints:
      flag.location_type === "route"
        ? complaintText(m.complaints_30d_total, m.suppression_k, locale)
        : complaintText(m.complaints_30d, m.suppression_k, locale),
    minComplaints: numText(m.threshold_min_route_complaints_30d ?? m.threshold_min_edge_complaints_30d, 0),
    distance: withUnit(m.nearest_stop_distance_m, units.m, 0),
    radius: withUnit(m.catchment_walk_radius_m, units.m, 0),
  });
}
