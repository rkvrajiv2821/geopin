import { useEffect, useRef, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { MeshBackground } from "../components/layout/MeshBackground";
import { GlassCard } from "../components/ui/GlassCard";
import { AnimatedList } from "../components/ui/AnimatedList";
import { LocationCard } from "../components/gbp/LocationCard";
import { GbpConnectButton } from "../components/gbp/GbpConnectButton";
import { useGbpLocations } from "../hooks/useGbpLocations";
import { extractErrorMessage } from "../lib/errors";

/**
 * Route: /clients/:id/gbp
 *
 * Lists the Google Business Profile locations connected to a client, with
 * an empty state to start the OAuth connect flow. Also lands here after
 * a successful connect: the backend's /gbp/oauth/callback redirects to
 * this route with ?connected=true, which we surface as a success banner
 * (the locations query below already refetches on mount, so no extra
 * fetch logic is needed).
 */
export default function ClientGbpPage() {
  const { id } = useParams<{ id: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const [showConnectedBanner, setShowConnectedBanner] = useState(false);
  const ranRef = useRef(false);

  const { data: locations, isLoading, isError, error } = useGbpLocations(id);

  useEffect(() => {
    if (ranRef.current) return;
    ranRef.current = true;

    if (searchParams.get("connected") === "true") {
      setShowConnectedBanner(true);
      const next = new URLSearchParams(searchParams);
      next.delete("connected");
      setSearchParams(next, { replace: true });
    }
  }, [searchParams, setSearchParams]);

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

  const hasLocations = !!locations && locations.length > 0;

  return (
    <PageWrapper className="p-6 max-w-4xl mx-auto">
      <MeshBackground />

      <div className="flex items-center justify-between gap-4 mb-6">
        <h1 className="text-2xl font-semibold text-white">
          Google Business Profile
        </h1>
        {hasLocations && (
          <GbpConnectButton clientBusinessId={id} className="text-sm px-4 py-2">
            Connect another location
          </GbpConnectButton>
        )}
      </div>

      {showConnectedBanner && (
        <GlassCard className="mb-6 border-green-500/40 bg-green-500/10">
          <p className="text-green-200 text-sm">
            Google Business Profile connected successfully.
          </p>
        </GlassCard>
      )}

      {isLoading && <p className="text-white/60">Loading locations…</p>}

      {isError && (
        <GlassCard className="border-red-500/40 bg-red-500/10">
          <p className="text-red-300 text-sm">
            {extractErrorMessage(
              error,
              "Failed to load Google Business Profile locations."
            )}
          </p>
        </GlassCard>
      )}

      {!isLoading && !isError && !hasLocations && (
        <GlassCard className="text-center">
          <h2 className="text-lg font-semibold text-white mb-2">
            No Google Business Profile connected yet
          </h2>
          <p className="text-white/60 mb-4">
            Connect a Google Business Profile to manage locations, categories,
            and syncing for this client.
          </p>
          <div className="flex justify-center">
            <GbpConnectButton clientBusinessId={id} />
          </div>
        </GlassCard>
      )}

      {!isLoading && !isError && hasLocations && (
        <AnimatedList>
          {locations.map((location) => (
            <div key={location.id} className="mb-4">
              <LocationCard location={location} />
            </div>
          ))}
        </AnimatedList>
      )}
    </PageWrapper>
  );
}
