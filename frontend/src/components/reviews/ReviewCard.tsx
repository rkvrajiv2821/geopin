import { Link } from "react-router-dom";
import { GlassCard } from "../ui/GlassCard";
import { SentimentBadge } from "./SentimentBadge";
import { cn } from "../../lib/utils";
import type { Review, ReviewReplyStatus } from "../../types/review";

const REPLY_STATUS_BADGE: Record<ReviewReplyStatus, string> = {
  draft: "bg-white/10 text-white/60 border-white/20",
  pending_approval: "bg-yellow-500/20 text-yellow-300 border-yellow-500/40",
  approved: "bg-blue-500/20 text-blue-300 border-blue-500/40",
  sent: "bg-green-500/20 text-green-300 border-green-500/40",
  rejected: "bg-red-500/20 text-red-300 border-red-500/40",
  failed: "bg-red-500/20 text-red-300 border-red-500/40",
};

const REPLY_STATUS_LABEL: Record<ReviewReplyStatus, string> = {
  draft: "Draft reply",
  pending_approval: "Pending approval",
  approved: "Approved, not sent",
  sent: "Reply sent",
  rejected: "Reply rejected",
  failed: "Reply failed to send",
};

/** Formats an ISO timestamp as a short absolute date/time, or a fallback. */
function formatReviewTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unknown date";
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

/** Renders a 1-5 rating as filled/empty star characters. */
function renderStars(rating: number): string {
  const clamped = Math.max(0, Math.min(5, Math.round(rating)));
  return "★".repeat(clamped) + "☆".repeat(5 - clamped);
}

interface ReviewCardProps {
  review: Review;
  /** When true (client-portal use), no action buttons are rendered. */
  readOnly?: boolean;
  /** Route to the review's detail page. Required when readOnly is false. */
  detailHref?: string;
}

/**
 * Summary card for a single Google review: reviewer, star rating, comment,
 * sentiment, and reply status. Non-read-only usage links out to the
 * review's detail page for the full reply workflow.
 */
export function ReviewCard({ review, readOnly = false, detailHref }: ReviewCardProps) {
  const replyStatus = review.reply?.status;

  return (
    <GlassCard className="flex flex-col gap-3">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold text-white">
            {review.reviewer_name ?? "Anonymous"}
          </h3>
          <p className="text-yellow-300 text-sm" aria-label={`${review.rating} out of 5 stars`}>
            {renderStars(review.rating)}
          </p>
        </div>
        <SentimentBadge sentiment={review.sentiment} />
      </div>

      {review.comment && (
        <p className="text-white/80 text-sm whitespace-pre-wrap">{review.comment}</p>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {replyStatus ? (
          <span
            className={cn(
              "text-xs font-medium px-2 py-1 rounded-full border",
              REPLY_STATUS_BADGE[replyStatus]
            )}
          >
            {REPLY_STATUS_LABEL[replyStatus]}
          </span>
        ) : (
          <span className="text-xs font-medium px-2 py-1 rounded-full border bg-white/10 text-white/60 border-white/20">
            No reply yet
          </span>
        )}
      </div>

      <p className="text-white/40 text-xs">{formatReviewTime(review.review_time)}</p>

      {readOnly ? (
        replyStatus === "pending_approval" && (
          <p className="text-white/50 text-xs italic">
            Read-only — a reply is pending agency approval.
          </p>
        )
      ) : (
        detailHref && (
          <div>
            <Link
              to={detailHref}
              className="text-brand-300 hover:text-brand-200 font-medium text-sm"
            >
              View / Reply &rarr;
            </Link>
          </div>
        )
      )}
    </GlassCard>
  );
}
