/**
 * Mirrors the backend's AuditReport response shape (backend/app/schemas/audit.py)
 * as returned by the /audits/* and /ai/audits/* endpoints. Keep in sync with
 * any changes made there.
 */

export type AuditIssueSeverity = "low" | "medium" | "high";

export type AuditTriggeredBy = "manual" | "scheduled";

export interface AuditCategoryBreakdown {
  completeness: number;
  verification: number;
  category_richness: number;
  review_engagement: number;
}

export interface AuditIssue {
  code: string;
  severity: AuditIssueSeverity;
  message: string;
  recommendation: string;
}

export interface AuditReport {
  id: number;
  gbp_location_id: number;
  overall_score: number;
  category_breakdown: AuditCategoryBreakdown;
  issues: AuditIssue[];
  snapshot_data: Record<string, unknown>;
  ai_summary: string | null;
  generated_at: string;
  triggered_by: AuditTriggeredBy;
}
