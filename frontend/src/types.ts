export type TabId =
  | 'overview'
  | 'services'
  | 'autosre'
  | 'guard'
  | 'investigator'
  | 'resilience'
  | 'scoreboard'
  | 'audit';

export interface TopologyNode {
  id: string;
  name: string;
  layer: string;
  district: string;
  region: string;
  fault_domain: string;
  criticality: number;
  base_latency_ms: number;
  base_error_rate: number;
  base_cpu_pct: number;
  base_power_mw: number;
  x: number;
  y: number;
  description: string;
}

export interface TopologyEdge {
  source: string;
  target: string;
  weight: number;
  edge_type: string;
}

export interface NodeState {
  id: string;
  health: number;
  status: 'healthy' | 'degraded' | 'critical' | 'shed' | 'contained';
  latency_ms: number;
  error_rate: number;
  cpu_pct: number;
  power_mw: number;
  anomaly_score: number;
  is_origin: boolean;
  is_symptom: boolean;
  shed: boolean;
}

export interface SimState {
  run_id: string;
  sim_time_sec: number;
  playing: boolean;
  speed: number;
  guard_enabled: boolean;
  active_scenario_id: string | null;
  active_scenario_title: string;
  inspired_by?: string | null;
  active_faults: Array<{ fault_id: string; node_id: string; fault_type: string; severity: number; description: string }>;
  nodes: Record<string, NodeState>;
  alerts_recent: Array<{ event_id: string; sim_time_sec: number; node_id: string; severity: string; message: string }>;
  alert_count: number;
  logs_recent: Array<{ event_id: string; sim_time_sec: number; node_id: string; level: string; message: string }>;
  change_events: Array<{ event_id: string; change_id: string; title: string; target_node: string; status: string; stage_pct: number; sim_time_sec: number }>;
  impact: {
    total_nodes: number;
    impacted_nodes: number;
    blast_radius_pct: number;
    fault_domains_hit: string[];
    total_fault_domains: number;
    avg_health: number;
    critical_services_up: number;
    critical_services_total: number;
    alert_count: number;
  };
}

export interface ServiceStatusItem {
  name: string;
  port: number;
  url: string;
  role: string;
  status: 'healthy' | 'down';
  latency_ms: number | null;
  breaker: {
    service: string;
    breaker_state: 'CLOSED' | 'OPEN' | 'HALF_OPEN';
    consecutive_failures: number;
    total_requests: number;
    total_failures: number;
  };
}

export interface IncidentReport {
  incident_id: string;
  title: string;
  severity: string;
  origin_node: string | null;
  origin_node_name: string;
  symptom_nodes: string[];
  cascade_edges: Array<{ source: string; target: string; hop: number; edge_type: string }>;
  root_cause_ranking: Array<{
    node_id: string;
    node_name: string;
    layer: string;
    confidence: number;
    raw_score: number;
    evidence: Array<{ id: string; kind: string; summary: string }>;
  }>;
  raw_alert_count: number;
  cluster_count: number;
  alert_compression_ratio: number;
  what_changed: Array<{
    event_id: string;
    title: string;
    target_node: string;
    change_type: string;
    score: number;
    time_delta_sec: number;
    status: string;
  }>;
  cause_classification: {
    category: string;
    confidence: number;
    probabilities: Record<string, number>;
    reasoning: string;
    signals_used: string[];
  };
  blast_radius: {
    blast_radius_pct: number;
    reachable_count?: number;
    fault_domains_at_risk: string[];
    critical_services_at_risk: string[];
  };
  counterfactual: {
    statement: string;
    blast_radius_reduction_pct: number;
    detection_earlier_min: number;
    without_guard: { blast_radius_pct: number; detection_min: number; estimated_downtime_min: number };
    with_guard: { blast_radius_pct: number; detection_min: number; estimated_downtime_min: number };
  };
  timeline: Array<{ time_label: string; title: string; citations: string[] }>;
  runbook: Array<{ step: number; action: string; priority: string; citations: string[] }>;
  pir_draft_markdown: string;
  analysis_latency_ms: number;
}
