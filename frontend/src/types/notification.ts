/**
 * Mirrors the backend's Notification model as returned by the
 * /notifications endpoints. Keep in sync with any changes made there.
 */

export type NotificationType =
  | "review_needs_reply"
  | "audit_completed"
  | "onboarding_invite_accepted"
  | "gbp_sync_error"
  | "ai_content_ready_for_approval";

export interface Notification {
  id: number;
  user_id: number;
  agency_id: number | null;
  type: NotificationType;
  title: string;
  message: string;
  link_url: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}
