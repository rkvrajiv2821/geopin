import { useParams } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { MeshBackground } from "../components/layout/MeshBackground";
import { GlassCard } from "../components/ui/GlassCard";
import { ReviewCard } from "../components/reviews/ReviewCard";
import { ReviewReplyEditor } from "../components/reviews/ReviewReplyEditor";
import { useReview } from "../hooks/useReviews";
import { extractErrorMessage } from "../lib/errors";

/**
 * Route: /clients/:clientId/reviews/:id
 *
 * Full detail view for a single review: the review itself (read-only card)
 * plus the AI reply lifecycle (draft/edit/approve/reject/send).
 */
export default function ReviewDetailPage() {
  const { id } = useParams<{ clientId: string; id: string }>();
  const reviewId = id ? Number(id) : undefined;

  const { data: review, isLoading, isError, error } = useReview(reviewId);

  if (isLoading || !review) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <MeshBackground />
        {isError ? (
          <GlassCard className="max-w-md text-center border-red-500/40 bg-red-500/10">
            <p className="text-red-300 text-sm">
              {extractErrorMessage(error, "Failed to load this review.")}
            </p>
          </GlassCard>
        ) : (
          <p className="text-white/70">Loading...</p>
        )}
      </PageWrapper>
    );
  }

  return (
    <PageWrapper className="p-6 max-w-2xl mx-auto flex flex-col gap-6">
      <MeshBackground />
      <ReviewCard review={review} readOnly />
      <ReviewReplyEditor review={review} />
    </PageWrapper>
  );
}
