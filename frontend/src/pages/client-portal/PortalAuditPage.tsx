import { PageWrapper } from "../../components/layout/PageWrapper";
import { MeshBackground } from "../../components/layout/MeshBackground";
import { GlassCard } from "../../components/ui/GlassCard";
import { ScoreGauge } from "../../components/audits/ScoreGauge";
import { useAuth } from "../../hooks/useAuth";
import { useGbpLocations } from "../../hooks/useGbpLocations";
import { useLatestAudit } from "../../hooks/useAudits";
import { extractErrorMessage } from "../../lib/errors";

/**
 * Route: /portal/audit
 *
 * Read-only AI profile audit view for the logged-in client_owner: their own
 * business's primary Google Business Profile location, its latest overall
 * score, and the AI-generated summary. No run/regenerate actions here —
 * client_owner only views audits, agency staff trigger them.
 */
export default function PortalAuditPage() {
  const { user } = useAuth();
  const { data: locations, isLoading: isLoadingLocations } = useGbpLocations(
    user?.client_business_id ?? undefined
  );

  const primaryLocation =
    locations?.find((location) => location.is_primary) ?? locations?.[0];
  const locationId = primaryLocation?.id;

  const {
    data: latestAudit,
    isLoading: isLoadingLatest,
    isError,
    error,
  } = useLatestAudit(locationId);

  if (!user?.client_business_id) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <MeshBackground />
        <GlassCard className="w-full max-w-md text-center">
          <p className="text-white/70 text-sm">
            No business is linked to your account yet.
          </p>
        </GlassCard>
      </PageWrapper>
    );
  }

  if (isLoadingLocations) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <MeshBackground />
        <p className="text-white/70">Loading...</p>
      </PageWrapper>
    );
  }

  if (locationId === undefined) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <MeshBackground />
        <GlassCard className="w-full max-w-md text-center">
          <p className="text-white/70 text-sm">
            No Google Business Profile connected yet.
          </p>
        </GlassCard>
      </PageWrapper>
    );
  }

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <MeshBackground />
      <GlassCard className="w-full max-w-md flex flex-col items-center text-center gap-4">
        <h1 className="text-2xl font-semibold text-white">
          Your Profile Audit
        </h1>

        {isLoadingLatest && <p className="text-white/60 text-sm">Loading…</p>}

        {isError && (
          <p className="text-white/50 text-sm">
            {extractErrorMessage(error, "No audit found yet.")}
          </p>
        )}

        {latestAudit && (
          <>
            <ScoreGauge score={latestAudit.overall_score} />
            <div className="w-full text-left">
              <div className="flex items-center gap-2 mb-2">
                <h2 className="text-sm font-medium text-white/70">Summary</h2>
                <span className="text-white/40 text-xs">
                  AI-generated summary
                </span>
              </div>
              {latestAudit.ai_summary ? (
                <p className="text-white/80 text-sm whitespace-pre-wrap">
                  {latestAudit.ai_summary}
                </p>
              ) : (
                <p className="text-white/50 text-sm">
                  No AI summary available yet.
                </p>
              )}
            </div>
          </>
        )}
      </GlassCard>
    </PageWrapper>
  );
}
