export interface EvidenceSpan {
  turn_index: number
  speaker: string
  quote: string
  start_char?: number
  end_char?: number
  rule_or_signal?: string
}

export interface Violation {
  id: string
  policy_id: string
  policy_name: string
  policy_version: number
  category: string
  severity: 'low' | 'medium' | 'high' | 'critical'
  source: 'deterministic' | 'ai'
  confidence: number
  explanation: string
  evidence_spans: EvidenceSpan[]
  evidence_available: boolean
  correlation_group?: string
  created_at: string
}

export interface InvariantResult {
  id: string
  invariant_id: string
  invariant_name: string
  passed: boolean
  details: string
  evidence_spans: EvidenceSpan[]
  created_at: string
}

export interface CallRecord {
  id: string
  call_id: string
  agent_id: string
  customer_anon_id: string
  call_timestamp: string
  duration_seconds: number
  transcript: Array<{
    turn_index: number
    speaker: string
    text: string
    timestamp_offset_sec?: number
  }>
  call_metadata: Record<string, unknown>
  ingested_at: string
  audit_id?: string
  risk_score?: number
  risk_level?: 'Low' | 'Medium' | 'High' | 'Critical'
  overall_status?: string
}

export interface AuditDetail {
  id: string
  call_id: string
  agent_id: string
  overall_status: string
  risk_score: number
  risk_level: string
  processing_duration_ms: number
  policy_version_snapshot: Record<string, number>
  auditor_version: string
  ai_provider_used: string
  ai_fallback_triggered: boolean
  ai_summary: string
  processing_timeline: Array<Record<string, unknown>>
  created_at: string
  violations_count: number
  transcript: CallRecord['transcript']
  call_timestamp?: string
  duration_seconds?: number
  customer_anon_id?: string
  violations: Violation[]
  invariant_results: InvariantResult[]
}

export interface PolicyVersion {
  id: string
  policy_id: string
  version: number
  name: string
  description: string
  category: string
  severity: string
  detection_method: string
  is_enabled: boolean
  created_at: string
}

export interface Policy {
  id: string
  name: string
  description: string
  category: string
  severity: 'low' | 'medium' | 'high' | 'critical'
  detection_method: 'deterministic' | 'ai' | 'hybrid'
  is_enabled: boolean
  is_critical_invariant: boolean
  current_version: number
  rules_config: Record<string, unknown>
  threshold: number
  created_at: string
  updated_at: string
  versions: PolicyVersion[]
}

export interface HumanReview {
  id: string
  alert_id: string
  audit_id?: string
  reviewer_id: string
  previous_status: string
  new_status: string
  notes: string
  created_at: string
}

export interface AlertItem {
  id: string
  audit_id?: string
  call_id?: string
  agent_id?: string
  alert_type: string
  severity: string
  title: string
  description: string
  review_status: 'pending_review' | 'confirmed_violation' | 'false_positive' | 'resolved'
  created_at: string
  updated_at: string
  reviews: HumanReview[]
}

export interface MetricsData {
  total_calls: number
  total_audits: number
  total_violations: number
  critical_violations: number
  compliance_percentage: number
  avg_latency_ms: number
  p50_latency_ms: number
  p95_latency_ms: number
  p99_latency_ms: number
  throughput_cps: number
  ai_fallback_rate: number
  processing_failures: number
  risk_distribution: Record<string, number>
  violation_by_category: Record<string, number>
  violation_trends: Array<{
    bucket: string
    calls: number
    violations: number
    critical: number
  }>
  recent_high_risk_calls: Array<{
    audit_id: string
    call_id: string
    agent_id: string
    risk_score: number
    risk_level: string
    overall_status: string
    created_at: string
  }>
  active_alerts_count: number
}
