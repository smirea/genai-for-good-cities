// SPDX-License-Identifier: Apache-2.0
export type ViewId = "profile" | "scenarios" | "chat" | "advisor";
export type Track = "residential_hoa" | "sme_premises" | "municipal_building";
export type LegalForm = "OSBB" | "ZhBK" | "SME" | "municipal" | "unregistered_hoa";
export type HeatingSystem = "district_heating" | "individual_gas" | "electric" | "solid_fuel" | "heat_pump";
export type Provenance = "verified_municipal_record" | "advisor_verified" | "user_reported" | "dated_reference_assumption";
export type AdvisorRole = "energy_advisor" | "municipal_energy_manager";
export type PersonaId = "andriy" | "iryna" | "kindergarten" | "olena";
export type ReportFormat = "pdf" | "md" | "json";

export interface FieldRecord {
  value: unknown;
  provenance: Provenance | string;
  user_reported_value: unknown;
  advisor_verified_value: unknown;
  advisor_note: string | null;
  advisor_verification_superseded?: boolean;
  verified_by: string | null;
  verified_at: string | null;
}

export interface AdvisorNote {
  actor_sub: string;
  actor_name: string;
  fields_updated: string[];
  note: string;
  timestamp: string;
  resulting_version: number;
}

export interface BuildingProfile {
  profile_id: string;
  version: number;
  track: Track;
  label?: string | null;
  is_synthetic_demo?: boolean;
  completeness_score: number;
  missing_fields: string[];
  comfort_concerns: string[];
  fields: Record<string, FieldRecord>;
  provenance_summary: Record<string, string[]>;
  advisor_notes: AdvisorNote[];
  scope_notices: string[];
  scope_notices_uk?: string[];
  privacy_notice: string;
  updated_at?: string;
}

export interface RangeTriple {
  low: number;
  mid: number;
  high: number;
}

export interface PaybackRange {
  low_years: number | null;
  mid_years: number | null;
  high_years: number | null;
  display_low: string;
  display_mid: string;
  display_high: string;
  exceeds_lifetime: boolean;
  basis: string;
  basis_uk?: string;
}

export interface HeatBalance {
  method: string;
  hdd_k_days?: number;
  r_before?: Record<string, number>;
  r_target?: Record<string, number>;
  specific_heat_before_kwh_m2: number;
  specific_heat_after_kwh_m2: number;
  wall_delta_kwh?: number;
  roof_delta_kwh?: number;
  windows_delta_kwh?: number;
  itp_delta_kwh?: number;
  capped_savings_kwh?: number;
  geometry_basis?: string;
}

export interface ScenarioItem {
  scenario_id: string;
  title_en: string;
  title_uk: string;
  measures: string[];
  source_refs?: string[];
  measure_lifetime_years: number;
  capex_uah: RangeTriple;
  net_capex_after_grant_uah: RangeTriple;
  indicative_grant_share: number;
  eligible_financing: string[];
  legal_form_eligibility_note: string;
  legal_form_eligibility_note_uk?: string;
  heat_balance_breakdown?: HeatBalance;
  annual_energy_savings_kwh: RangeTriple;
  annual_heating_savings_gcal: RangeTriple;
  annual_owner_savings_uah?: RangeTriple;
  annual_municipal_savings_uah?: RangeTriple;
  annual_co2_reduction_tonnes: RangeTriple;
  outage_autonomy_hours: RangeTriple | null;
  owner_payback_years: PaybackRange;
  owner_payback_after_grant_years: PaybackRange;
  municipal_fiscal_payback_years: PaybackRange;
}

export interface BaselineSummary {
  floor_area_m2: number;
  annual_heating_kwh: number;
  annual_heating_gcal: number;
  annual_heating_mwh: number;
  heating_season_normalization_factor: number;
  baseline_basis: string;
  baseline_basis_uk?: string;
  diesel_generator_litres_per_year: number;
  diesel_generator_kwh_per_year: number;
  specific_heat_intensity_kwh_m2_yr?: number;
  needs_building_itp?: boolean;
}

export interface ScenarioRun {
  run_id: string;
  profile_id: string;
  profile_version: number;
  track?: Track;
  inputs_hash: string;
  catalogue_version: string;
  catalogue_effective_date: string;
  as_of_date: string;
  catalogue_stale_warning: boolean;
  catalogue_staleness_notice: string | null;
  catalogue_staleness_notice_uk?: string | null;
  grant_share_override?: number | null;
  preliminary_not_an_energy_audit: boolean;
  disclaimer_en: string;
  disclaimer_uk: string;
  scope_notices: string[];
  scope_notices_uk?: string[];
  data_quality_warnings?: string[];
  data_quality_warnings_uk?: string[];
  baseline_summary: BaselineSummary;
  scenarios: ScenarioItem[];
  created_at?: string;
}

export interface CatalogueMeasure {
  measure_id: string;
  name_en: string;
  name_uk: string;
  standard_ref: string;
  effective_date: string;
  validation_status: string;
  units: string;
  unit_cost_uah: RangeTriple;
  lifetime_years: number;
  limitations: string;
  limitations_uk?: string;
}

export interface CatalogueFinancing {
  programme_id: string;
  name_en: string;
  name_uk: string;
  administrator: string;
  eligible_legal_forms: string[];
  excluded_legal_forms?: string[];
  indicative_grant_share: number;
  effective_date: string;
  validation_status: string;
  limitations: string;
  limitations_uk?: string;
}

export interface CataloguePayload {
  catalogue_version: string;
  effective_date: string;
  as_of: string;
  age_days: number;
  staleness_threshold_days?: number;
  stale_warning: boolean;
  staleness_notice: string | null;
  staleness_notice_uk?: string | null;
  validation_status: string;
  conversions_and_tariffs: {
    gcal_to_mwh: number;
    natural_gas_kwh_per_m3: number;
    diesel_generator_kwh_per_litre: number;
    heating_season_standard_days: number;
    climate_zone?: string;
    tariffs_uah: {
      district_heating_regulated_per_gcal: number;
      district_heating_actual_municipal_cost_per_gcal: number;
      natural_gas_residential_per_m3?: number;
      natural_gas_commercial_per_m3?: number;
      electricity_residential_per_kwh: number;
      electricity_sme_per_kwh: number;
      diesel_per_litre: RangeTriple;
    };
  };
  measures: CatalogueMeasure[];
  financing_programmes: CatalogueFinancing[];
}

export interface AdvisorProfileSummary {
  profile_id: string;
  label: string | null;
  is_synthetic_demo?: boolean;
  track: Track;
  version: number;
  completeness_score: number;
  legal_form: string | null;
  building_type: string | null;
  district: string | null;
  updated_at?: string;
}

export interface ProfileForm {
  track: Track;
  legal_form: LegalForm | null;
  district: string | null;
  building_type: string | null;
  construction_year: number | null;
  floors: number | null;
  floor_area_m2: number | null;
  heating_system: HeatingSystem | null;
  has_building_itp: boolean | null;
  connected_to_municipal_ctp: boolean | null;
  annual_heating_gcal: number | null;
  annual_gas_m3: number | null;
  annual_electricity_kwh: number | null;
  heating_season_days_observed: number | null;
  critical_load_kw: number | null;
  outage_hours_per_day: number | null;
  diesel_generator_litres_per_month: number | null;
  include_industrial_process_audit: boolean;
  comfort_concerns: string[];
}

export interface StaleConflict {
  runId: string;
  runVersion: number;
  profileVersion: number | null;
  detail: string;
  format: ReportFormat;
}
