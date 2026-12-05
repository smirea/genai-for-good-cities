// SPDX-License-Identifier: Apache-2.0
export type ViewId = "corridors" | "flags" | "chat" | "feedback";
export type Role = "mobility_planner" | "mobility_analyst";
export type DataStatus = "sufficient" | "insufficient_evidence";

export interface SnapshotMeta {
  snapshot_id: string;
  captured_at: string;
  period_label: string;
}

export interface LocalizedNames {
  name_sq: string;
  name_sr_latn: string;
  name_sr_cyrl: string;
  name_en?: string;
}

export interface RouteSummary {
  route_id: string;
  route_name_sq: string;
  route_name_sr_latn: string;
  route_name_sr_cyrl: string;
  route_name_en: string;
  corridor_summary: string;
  scheduled_headway_min: number;
  observed_headway_min: number | null;
  headway_variance_pct: number | null;
  mean_peak_delay_min: number | null;
  gps_age_hours: number | null;
  gps_coverage_pct: number;
  data_status: DataStatus;
  complaints_30d_total: number | string;
  stop_count?: number;
  in_jurisdiction_stop_count?: number;
  jurisdiction_note?: string | null;
}

export interface BusStop extends LocalizedNames {
  stop_id: string;
  name_en: string;
  neighborhood_id?: string;
  lon: number;
  lat: number;
  inside_pristina_jurisdiction: boolean;
}

export interface RouteProfile extends RouteSummary {
  snapshot_id: string;
  snapshot_captured_at?: string;
  gps_last_seen_at: string | null;
  suppression_k?: number;
  suppressed_neighborhood_cells?: number;
  complaints_by_neighborhood: Record<string, number | string>;
  stops: BusStop[];
  evidence_doc_ids: string[];
  jurisdiction_note: string | null;
  underreporting_caveat: string;
}

export interface FlagRevision {
  revision_id: string;
  snapshot_id: string;
  evaluated_at: string;
}

export interface DispositionRecord {
  audit_id: number;
  flag_id: string;
  revision_id?: string;
  status: string;
  note: string;
  actor_sub: string;
  actor_name: string;
  recorded_at: string;
}

export interface RouteFlag {
  flag_id: string;
  revision_id?: string;
  flag_type: string;
  location_type: "route" | "neighborhood";
  location_id: string;
  location_label: string;
  snapshot_id: string;
  threshold_profile_version: string;
  threshold_profile_status: string;
  engine_version: string;
  triggered_rule: string;
  metrics: Record<string, unknown>;
  evidence_doc_ids: string[];
  underreporting_caveat: string;
  disposition: DispositionRecord | null;
  disposition_history?: DispositionRecord[];
}

export interface CorridorRoute {
  route_id: string;
  label: string;
  data_status: DataStatus;
  headway_variance_pct: number | null;
  stops: BusStop[];
}

export interface CorridorNeighborhood extends LocalizedNames {
  neighborhood_id: string;
  lon: number;
  lat: number;
  nearest_stop_distance_m: number;
  outside_catchment: boolean;
  complaints_30d_display: string;
  growth_note: string;
}

export interface SpatialCorridors {
  snapshot_id: string;
  catchment_walk_radius_m: number;
  borders_drawn: boolean;
  routes: CorridorRoute[];
  neighborhoods: CorridorNeighborhood[];
}

export interface RouteDelta {
  route_id: string;
  from_data_status: DataStatus;
  to_data_status: DataStatus;
  from_headway_variance_pct: number | null;
  to_headway_variance_pct: number | null;
  delta_headway_variance_pct: number | null;
  from_peak_delay_min: number | null;
  to_peak_delay_min: number | null;
  delta_peak_delay_min: number | null;
  from_complaints_30d: number | null;
  to_complaints_30d: number | null;
  delta_complaints_30d: number | null;
  complaints_suppressed: boolean;
}

export interface FlagRef {
  location_type: string;
  location_id: string;
  flag_type: string;
}

export interface SnapshotDiff {
  from_snapshot_id: string;
  to_snapshot_id: string;
  route_deltas: RouteDelta[];
  newly_triggered_flags: FlagRef[];
  resolved_flags: FlagRef[];
  persisting_flag_count: number;
}

export interface EvidenceChunk {
  document_id: string;
  document_name: string;
  locator: string;
  original_language: string;
  snippet: string;
  original_text?: string;
  original_excerpt?: string;
}

export interface FeedbackCell {
  neighborhood_id: string;
  neighborhood_label: string;
  theme_id: string;
  theme_label_en: string;
  theme_label_sq: string;
  theme_label_sr: string;
  count: number | null;
  suppressed: boolean;
  suppression_reason: string | null;
  display_value: string;
}

export interface SocialItem {
  corridor_or_area: string;
  topic: string;
  mention_band: string;
  tone_summary: string;
}

export interface FeedbackDashboard {
  suppression_k: number;
  suppressed_cell_count: number;
  primary_suppressed_count: number;
  secondary_suppressed_count: number;
  underreporting_caveat: string;
  cells: FeedbackCell[];
  social_media_sentiment: {
    data_origin: string;
    requires_dpia: boolean;
    scraping_enabled: boolean;
    caveat: string;
    items: SocialItem[];
  };
}

export interface Thresholds {
  threshold_profile_version: string;
  threshold_profile_status: "placeholder_not_municipal_policy";
  max_headway_variance_pct: number;
  max_peak_delay_min: number;
  min_route_complaints_30d: number;
  max_gps_age_hours: number;
  min_gps_coverage_pct: number;
  catchment_walk_radius_m: number;
  min_edge_complaints_30d: number;
}
