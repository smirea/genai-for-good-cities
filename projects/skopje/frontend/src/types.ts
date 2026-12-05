// SPDX-License-Identifier: Apache-2.0
export type ViewId = "review" | "spatial" | "obligations" | "impact";
export type StaffRole = "cadastre_approver" | "cadastre_reviewer" | "gis_planner";
export type SampleKind = "ambiguous" | "albanian" | "ocr";
export type DecisionAction = "edit" | "approve" | "reject";
export type ObligationFilter = "all" | "overdue" | "planned" | "executed" | "verified";

export interface CandidateParcel {
  parcel_id: string;
  ko_display: string;
  kp: string;
  municipality_id: string;
  street_address: string;
  lon: number;
  lat: number;
}

export interface ProposedCadastreAction {
  action_type: string;
  removal_stage_on_approve?: string;
  tree_ids?: string[];
  requested_count?: number;
  species_raw?: string;
  species_canonical: string;
  circumference_cm?: number | null;
  dbh_cm?: number | null;
  ko_display?: string;
  kp?: string;
  source_locator?: string;
  source_snippet?: string;
}

export interface ProposedObligationAction {
  action_type: string;
  target_register?: string;
  status?: string;
  required_trees: number;
  species_canonical: string;
  due_date?: string | null;
  ko_display: string;
  kp: string;
  source_locator?: string;
  source_snippet?: string;
}

export interface FieldProvenance {
  field: string;
  value: unknown;
  source_locator: string;
  source_snippet: string;
  extraction_method: string;
  confidence: number;
  needs_manual_verification: boolean;
}

export interface Proposal {
  proposal_id: string;
  extraction_id: string;
  permit_no: string;
  issuing_authority: string;
  status: string;
  chat_index_status?: string;
  cadastre_version: number;
  committed_cadastre_version: number | null;
  created_at?: string;
  updated_at?: string;
  language?: string;
  extraction_method: string;
  base_confidence: number;
  cadastral_municipality_ko: string | null;
  parcel_kp: string | null;
  municipality_id: string;
  municipality_name: string;
  candidate_parcels: CandidateParcel[];
  coordinates?: { lon: number; lat: number } | null;
  uncertainty_flags: string[];
  uncertainty_reasons: string[];
  crs_info?: { source_crs: string; target_crs: string; crs_pipeline: string; uncertainty_m: number | null };
  proposed_cadastre_actions: ProposedCadastreAction[];
  proposed_obligation_actions: ProposedObligationAction[];
  field_provenance?: FieldProvenance[];
  redacted_text: string;
  redaction_log: Array<{ field: string; replacement: string }>;
  source_units: Array<{ locator: string; text: string }>;
  reviewer_note?: string | null;
  governance_notice?: string;
}

export interface Obligation {
  obligation_id: string;
  permit_no: string;
  issuing_authority: string;
  municipality_id: string;
  municipality_name_mk: string;
  municipality_name_sq: string;
  municipality_name_en: string;
  ko_display: string;
  kp: string;
  required_trees: number;
  verified_trees: number;
  unfulfilled_trees?: number;
  species_canonical: string;
  due_date: string | null;
  status: string;
  effective_status?: string;
  is_past_due?: boolean;
  lon: number;
  lat: number;
  counted_in_official_cadastre: boolean;
  chat_index_status?: string;
}

export interface CadastreFeature {
  id?: string;
  geometry: { type: string; coordinates: unknown };
  properties: Record<string, unknown>;
}

export interface AuditEntry {
  audit_id: number;
  timestamp: string;
  actor_name: string;
  actor_roles?: string[];
  action: string;
  target_type: string;
  target_id: string;
  detail: Record<string, unknown>;
}

export interface NearTree {
  tree_id: string;
  ko_display: string;
  kp: string;
  species_canonical: string;
  dbh_cm: number;
  status: string;
  distance_m: number;
}

export interface NearZone {
  zone_id: string;
  name: string;
  zone_type: string;
  area_m2: number;
  distance_m: number;
  inside_zone: boolean;
}

export interface NearObligation {
  obligation_id: string;
  permit_no: string;
  ko_display: string;
  kp: string;
  required_trees: number;
  species_canonical: string;
  due_date: string | null;
  status: string;
  distance_m: number;
}

export interface SpatialResult {
  query: { lon: number; lat: number; radius_m: number; metric_crs?: string };
  cadastre_trees: NearTree[];
  green_zones: NearZone[];
  obligations: NearObligation[];
  related_document_ids: string[];
  summary: {
    active_trees_within_radius: number;
    removed_trees_within_radius: number;
    green_zones_within_radius: number;
    obligations_within_radius: number;
    planned_obligation_trees_within_radius: number;
  };
}

export interface MunicipalityRow {
  municipality_id: string;
  name_mk: string;
  name_mk_latn: string;
  name_sq: string;
  name_en: string;
  centroid?: { lon: number; lat: number };
  uhi_delta_c: number;
  biotope_canopy_pct: number;
  impervious_surface_pct?: number;
  active_cadastre_trees: number;
  removed_cadastre_trees: number;
  unfulfilled_obligation_trees: number;
  overdue_obligation_trees: number;
  verified_replacement_trees?: number;
  priority_score: number;
  priority_tier: string;
  flag_reasons: string[];
}

export interface ImpactPayload {
  data_layer_badge: string;
  cadastre_version: number;
  disclaimer: string;
  municipalities: MunicipalityRow[];
}

export interface Actor {
  name: string;
  roles: string[];
  dev?: boolean;
}

export interface DecisionError {
  status: number | null;
  code: string | null;
  message: string;
}
