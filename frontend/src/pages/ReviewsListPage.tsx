import { useState } from "react";
import { useParams } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { MeshBackground } from "../components/layout/MeshBackground";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { AnimatedList } from "../components/ui/AnimatedList";
import { ReviewCard } from "../components/reviews/ReviewCard";
import { useGbpLocations } from "../hooks/useGbpLocations";
import { useReviews, useSyncReviews } from "../hooks/useReviews";
import { extractErrorMessage } from "../lib/errors";
import type { ReviewReplyStatus, ReviewSentiment } from "../types/review";

const STATUS_OPTIONS: { value: ReviewReplyStatus | ""; label: string }[] = [
  { value: "", label: "All statuses" },
  { value: "draft", label: "Draft" },
  { value: "pending_approval", label: "Pending approval" },
  { value: "approved", label: "Approved" },
  { value: "sent", label: "Sent" },
  { value: "rejected", label: "Rejected" },
  { value: "failed", label: "Failed" },
];

const SENTIMENT_OPTIONS: { value: ReviewSentiment | ""; label: string }[] = [
  { value: "", label: "All sentiments" },
  { value: "positive", label: "Positive" },
  { value: "neutral", label: "Neutral" },
  { value: "negative", label: "Negative" },
];

/**
 * Route: /clients/:id/reviews
 *
 * Lists a client's Google reviews for their primary GBP location, with a
 * manual "Sync reviews" action and sentiment/status filters. Mirrors
 * ClientGbpPage's layout: MeshBackground, PageWrapper, loading/error/empty
 * states, AnimatedList of cards.
 */
export default function ReviewsListPage() {
  const { id } = useParams<{ id: string }>();
  const [statusFilter, setStatusFilter] = useState<ReviewReplyStatus | "">("");
  const [sentimentFilter, setSentimentFilter] = useState<ReviewSentiment | "">("");

  const { data: locations, isLoading: isLoadingLocations } = useGbpLocations(id);
  // Assume the first/primary location, matching ClientGbpPage's simple
  // single-location assumption.
  const location = locations?.find((l) => l.is_primary) ?? locations?.[0];

  const {
    data: reviews,
    isLoading: isLoadingReviews,
    isError,
    error,
  } = useReviews(location?.id, {
    status: statusFilter || undefined,
    sentiment: sentimentFilter || undefined,
  });

  const syncReviews = useSyncReviews();

  if (!id) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <MeshBackground />
        <GlassCard className="max-w-md text-center">
          <p className="text-white/70">Missing client id.</p>
        </GlassCard>
      </PageWrapper>
    );
  }

  const isLoading = isLoadingLocations || isLoadingReviews;
  const hasReviews = !!reviews && reviews.length > 0;

  const handleSync = (): void => {
    if (!location) return;
    syncReviews.mutate(location.id);
  };

  return (
    <PageWrapper className="p-6 max-w-4xl mx-auto">
      <MeshBackground />

      <div className="flex items-center justify-between gap-4 mb-6">
        <h1 className="text-2xl font-semibold text-white">Reviews</h1>
        {location && (
          <GradientButton
            type="button"
            onClick={handleSync}
            disabled={syncReviews.isPending}
            className="text-sm px-4 py-2"
          >
            {syncReviews.isPending ? "Syncing..." : "Sync reviews"}
          </GradientButton>
        )}
      </div>

      {syncReviews.isError && (
        <GlassCard className="mb-6 border-red-500/40 bg-red-500/10">
          <p className="text-red-300 text-sm">
            {extractErrorMessage(syncReviews.error, "Failed to sync reviews.")}
          </p>
        </GlassCard>
      )}

      {!isLoadingLocations && !location && (
        <GlassCard className="text-center">
          <h2 className="text-lg font-semibold text-white mb-2">
            No Google Business Profile connected
          </h2>
          <p className="text-white/60">
            Connect a Google Business Profile for this client before syncing
            reviews.
          </p>
        </GlassCard>
      )}

      {location && (
        <>
          <div className="flex flex-wrap gap-3 mb-6">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as ReviewReplyStatus | "")}
              className="rounded-full bg-white/10 border border-white/20 text-white text-sm px-4 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500/60"
            >
              {STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value} className="text-black">
                  {opt.label}
                </option>
              ))}
            </select>
            <select
              value={sentimentFilter}
              onChange={(e) => setSentimentFilter(e.target.value as ReviewSentiment | "")}
              className="rounded-full bg-white/10 border border-white/20 text-white text-sm px-4 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500/60"
            >
              {SENTIMENT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value} className="text-black">
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          {isLoading && <p className="text-white/60">Loading reviews…</p>}

          {isError && (
            <GlassCard className="border-red-500/40 bg-red-500/10">
              <p className="text-red-300 text-sm">
                {extractErrorMessage(error, "Failed to load reviews.")}
              </p>
            </GlassCard>
          )}

          {!isLoading && !isError && !hasReviews && (
            <GlassCard className="text-center">
              <p className="text-white/60">
                No reviews found. Try syncing or adjusting your filters.
              </p>
            </GlassCard>
          )}

          {!isLoading && !isError && hasReviews && (
            <AnimatedList>
              {reviews.map((review) => (
                <div key={review.id} className="mb-4">
                  <ReviewCard
                    review={review}
                    detailHref={`/clients/${id}/reviews/${review.id}`}
                  />
                </div>
              ))}
            </AnimatedList>
          )}
        </>
      )}
    </PageWrapper>
  );
}
