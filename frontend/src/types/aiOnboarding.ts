/**
 * Mirrors the backend's AiOnboardingDraft response shape as returned by the
 * /ai/onboarding endpoints. Keep in sync with any changes made there.
 */

export type AiOnboardingDraftStatus =
  | "draft"
  | "approved"
  | "rejected"
  | "applied";

export interface AiOnboardingDraftInputSummary {
  business_name?: string;
  website_url?: string | null;
  industry_hint?: string | null;
}

export interface AiOnboardingQnaPair {
  question: string;
  answer: string;
}

export interface AiOnboardingDraft {
  id: number;
  client_business_id: number;
  input_summary: AiOnboardingDraftInputSummary;
  generated_description: string;
  generated_categories: string[];
  generated_qna: AiOnboardingQnaPair[];
  status: AiOnboardingDraftStatus;
  reviewed_by_user_id: number | null;
  reviewed_at: string | null;
  ai_generation_log_id: number | null;
  created_at: string;
}

/** Payload accepted by POST /ai/onboarding/drafts/{id}/approve (partial edits). */
export interface AiOnboardingApproveInput {
  edited_description?: string;
  edited_categories?: string[];
  edited_qna?: AiOnboardingQnaPair[];
}
