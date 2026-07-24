/**
 * Mirrors the backend's Review/ReviewReply response shapes as returned by
 * the /reviews and /ai/reviews endpoints. Keep in sync with any changes
 * made there.
 */

export type ReviewSentiment = "positive" | "neutral" | "negative";

export type ReviewReplyStatus =
  | "draft"
  | "pending_approval"
  | "approved"
  | "sent"
  | "rejected"
  | "failed";

export type ReviewReplyDraftedBy = "ai" | "human";

export interface ReviewReply {
  id: number;
  review_id: number;
  draft_text: string;
  edited_text: string | null;
  final_text: string | null;
  status: ReviewReplyStatus;
  drafted_by: ReviewReplyDraftedBy;
  approved_by_user_id: number | null;
  approved_at: string | null;
  sent_at: string | null;
  google_reply_synced: boolean;
  error_message: string | null;
}

export interface Review {
  id: number;
  gbp_location_id: number;
  google_review_id: string;
  reviewer_name: string | null;
  reviewer_photo_url: string | null;
  rating: number;
  comment: string | null;
  review_time: string;
  sentiment: ReviewSentiment | null;
  sentiment_score: number | null;
  tags: string[] | null;
  is_replied: boolean;
  synced_at: string;
  reply: ReviewReply | null;
}

/** Filters accepted by GET /reviews. */
export interface ReviewFilters {
  status?: ReviewReplyStatus;
  sentiment?: ReviewSentiment;
}
