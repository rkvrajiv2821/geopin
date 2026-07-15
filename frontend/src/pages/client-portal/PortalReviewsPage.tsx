import { PageWrapper } from "../../components/layout/PageWrapper";
import { GlassCard } from "../../components/ui/GlassCard";
import { AnimatedList } from "../../components/ui/AnimatedList";
import { ReviewCard } from "../../components/reviews/ReviewCard";
import { useAuth } from "../../hooks/useAuth";
import { useGbpLocations } from "../../hooks/useGbpLocations";
import { useReviews } from "../../hooks/useReviews";
import { extractErrorMessage } from "../../lib/errors";

/**
 * Route: /portal/reviews
 *
 * Read-only client-portal view of the logged-in client_owner's Google
 * reviews (mirrors ClientPortalProfilePage's pattern: resolve the user's
 * own client_business_id, reuse the shared GBP locations hook to find
 * their primary location, then list reviews). client_owner never gets
 * reply actions — replies are agency-only to approve/send — so ReviewCard
 * is rendered with readOnly.
 */
export default function PortalReviewsPage() {
  const { user } = useAuth();
  const { data: locations, isLoading: isLoadingLocations } = useGbpLocations(
    user?.client_business_id ?? undefined
  );
  const location = locations?.find((l) => l.is_primary) ?? locations?.[0];

  const {
    data: reviews,
    isLoading: isLoadingReviews,
    isError,
    error,
  } = useReviews(location?.id);

  const isLoading = isLoadingLocations || isLoadingReviews;
  const hasReviews = !!reviews && reviews.length > 0;

  return (
    <PageWrapper className="p-6 max-w-2xl mx-auto">
      <h1 className="text-2xl font-semibold text-white mb-1">Your reviews</h1>
      <p className="text-white/60 text-sm mb-6">
        Recent Google reviews for your business, along with reply status.
      </p>

      {!user?.client_business_id ? (
        <GlassCard className="text-center">
          <p className="text-white/60 text-sm">
            No business is linked to your account yet.
          </p>
        </GlassCard>
      ) : isLoading ? (
        <p className="text-white/60">Loading reviews…</p>
      ) : isError ? (
        <GlassCard className="border-red-500/40 bg-red-500/10">
          <p className="text-red-300 text-sm">
            {extractErrorMessage(error, "Could not load your reviews right now.")}
          </p>
        </GlassCard>
      ) : !location ? (
        <GlassCard className="text-center">
          <p className="text-white/60 text-sm">
            No Google Business Profile connected yet.
          </p>
        </GlassCard>
      ) : !hasReviews ? (
        <GlassCard className="text-center">
          <p className="text-white/60 text-sm">No reviews yet.</p>
        </GlassCard>
      ) : (
        <AnimatedList>
          {reviews.map((review) => (
            <div key={review.id} className="mb-4">
              <ReviewCard review={review} readOnly />
            </div>
          ))}
        </AnimatedList>
      )}
    </PageWrapper>
  );
}
