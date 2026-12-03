export type Decision = 'TRY' | 'CAUTION' | 'AVOID' | 'INSUFFICIENT'
export type Mode = 'EVALUATE' | 'DISCOVER'
export interface SessionUser { public_id: string; user_type: 'GUEST' | 'PHONE' | 'ADMIN'; display_name: string | null; phone_masked: string | null }
export interface SessionResponse { user: SessionUser; expires_at: string }

export interface Profile { skills: string[]; hours_per_week: number | null; max_loss_cny: number | null }
export interface EvaluationResult {
  kind: 'EVALUATE'; decision: Decision; headline: string; summary: string
  confidence: 'HIGH' | 'MEDIUM' | 'LOW'; evidence_level: 'SUFFICIENT' | 'PARTIAL' | 'INSUFFICIENT'
  reasons: { text: string; basis: string }[]
  facts: { claim_id: string; text: string; source_snapshot_ids: number[] }[]
  user_claims: string[]; unknowns: string[]
  risk_flags: { code: string; severity: 'LOW' | 'MEDIUM' | 'HIGH'; explanation: string }[]
  economics: { currency: 'CNY'; upfront_cost: number | null; monthly_revenue: number | null; monthly_cost: number | null; monthly_profit: number | null; payback_months: number | null; assumptions: string[]; limitations: string }
  actions: { step: string; why: string; estimated_cost_cny: number | null }[]
  reversal_conditions: string[]; follow_up: string | null
}
export interface DiscoverResult {
  kind: 'DISCOVER'; status: 'RECOMMENDATIONS' | 'NO_MATCH'; headline: string; profile_summary: string
  recommendations: { opportunity_id: number; title: string; fit_reason: string; main_risk: string; first_validation_step: string; budget_note: string; confidence: string }[]
  limitations: string[]; follow_up: string | null
}
export interface Assessment {
  assessment_id: string; mode: Mode; question: string; status: string; current_version: number
  result: EvaluationResult | DiscoverResult | null; created_at: string; model_name: string | null
  error_code: string | null
  sources: { source_snapshot_id: number; url: string; title: string; publisher: string | null; fetched_at: string }[]
}
export interface Opportunity {
  opportunity_id: number; slug: string; title: string; category: string; summary: string
  suitable_conditions: string[]; risk_notes: string[]; first_step: string; reviewed_at: string | null
  budget_min_cny: number | null; budget_max_cny: number | null; hours_per_week_min: number | null
  action_steps?: string[]; source_notes?: string | null; published_at?: string | null; status?: string
}
export interface Health { status: string; database: string; ai_configured: boolean; search_configured: boolean; ai_notice: string }
