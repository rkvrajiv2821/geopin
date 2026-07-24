import { PageWrapper } from "../../components/layout/PageWrapper";
import { GlassCard } from "../../components/ui/GlassCard";
import { AnimatedList } from "../../components/ui/AnimatedList";
import { useAuth } from "../../hooks/useAuth";
import { useGbpLocations } from "../../hooks/useGbpLocations";

/**
 * Read-only client-portal view of the client's business profile
 * (/portal/profile). This module doesn't own the GBP data-fetching
 * contract, so it keeps things simple: a read-only list of connected
 * Google Business Profile locations, sourced from the same
 * useGbpLocations hook the agency-side GBP module uses.
 */
export default function ClientPortalProfilePage() {
  const { user } = useAuth();
  const { data: locations, isLoading, isError } = useGbpLocations(
    user?.client_business_id ?? undefined
  );

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <GlassCard className="w-full max-w-md">
        <h1 className="text-2xl font-semibold mb-1">Your business profile</h1>
        <p className="text-sm text-gray-500 mb-6">
          Google Business Profile connection status will appear here.
        </p>

        {!user?.client_business_id ? (
          <p className="text-sm text-gray-500">
            No business is linked to your account yet.
          </p>
        ) : isLoading ? (
          <p className="text-sm text-gray-500">Loading...</p>
        ) : isError ? (
          <p className="text-sm text-red-500">
            Could not load your business profile right now.
          </p>
        ) : locations && locations.length > 0 ? (
          <AnimatedList>
            {locations.map((location) => (
              <div
                key={location.id}
                className="py-2 border-b border-white/10 last:border-b-0"
              >
                <p className="font-medium">{location.business_name}</p>
                <p className="text-sm text-gray-500">
                  {location.primary_category} &middot; {location.sync_status}
                </p>
              </div>
            ))}
          </AnimatedList>
        ) : (
          <p className="text-sm text-gray-500">
            No Google Business Profile connected yet.
          </p>
        )}
      </GlassCard>
    </PageWrapper>
  );
}
