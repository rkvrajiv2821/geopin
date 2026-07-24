import { useParams } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { MeshBackground } from "../components/layout/MeshBackground";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { ScoreGauge } from "../components/audits/ScoreGauge";
import { IssueList } from "../components/audits/IssueList";
import { TrendChart } from "../components/audits/TrendChart";
import { useGbpLocations } from "../hooks/useGbpLocations";
import {
  useAuditHistory,
  useLatestAudit,
  useRegenerateInsights,
  useRunAudit,
} from "../hooks/useAudits";
import { extractErrorMessage } from "../lib/errors";

/**
 * Route: /clients/:id/audit
 *
 * AI profile audit & insights for a client's primary Google Business
 * Profile location: overall score, issue breakdown, score trend history,
 * and an AI-generated summary, with actions to run a new audit or
 * regenerate just the AI insights.
 */
export default function AuditPage() {
  const { id } = useParams<{ id: string }>();

  const { data: locations, isLoading: isLoadingLocations } =
    useGbpLocations(id);

  const primaryLocation =
    locations?.find((location) => location.is_primary) ?? locations?.[0];
  const locationId = primaryLocation?.id;

  const {
    data: latestAudit,
    isLoading: isLoadingLatest,
    isError: isLatestError,
    error: latestError,
  } = useLatestAudit(locationId);
  const { data: history } = useAuditHistory(locationId);

  const runAudit = useRunAudit();
  const regenerateInsights = useRegenerateInsights();

  const handleRunAudit = (): void => {
    if (locationId === undefined) return;
    runAudit.mutate(locationId);
  };

  const handleRegenerateInsights = (): void => {
    if (locationId === undefined) return;
    regenerateInsights.mutate(locationId);
  };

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
        <GlassCard className="max-w-md text-center">
          <h2 className="text-lg font-semibold text-white mb-2">
            No Google Business Profile connected
          </h2>
          <p className="text-white/60 text-sm">
            Connect a Google Business Profile for this client before running
            an audit.
          </p>
        </GlassCard>
      </PageWrapper>
    );
  }

  const isBusy = runAudit.isPending || regenerateInsights.isPending;

  return (
    <PageWrapper className="p-6 max-w-4xl mx-auto">
      <MeshBackground />

      <div className="flex items-center justify-between gap-4 mb-6 flex-wrap">
        <h1 className="text-2xl font-semibold text-white">
          AI Profile Audit &amp; Insights
        </h1>
        <div className="flex gap-3">
          <GradientButton
            type="button"
            onClick={handleRunAudit}
            disabled={isBusy}
            className="text-sm px-4 py-2"
          >
            {runAudit.isPending ? "Running..." : "Run New Audit"}
          </GradientButton>
          <GradientButton
            type="button"
            onClick={handleRegenerateInsights}
            disabled={isBusy || !latestAudit}
            className="text-sm px-4 py-2"
          >
            {regenerateInsights.isPending
              ? "Regenerating..."
              : "Regenerate AI Insights"}
          </GradientButton>
        </div>
      </div>

      {(runAudit.isError || regenerateInsights.isError) && (
        <GlassCard className="mb-6 border-red-500/40 bg-red-500/10">
          <p className="text-red-300 text-sm">
            {extractErrorMessage(
              runAudit.error ?? regenerateInsights.error,
              "That action failed. Please try again."
            )}
          </p>
        </GlassCard>
      )}

      {isLoadingLatest && <p className="text-white/60 mb-6">Loading audit…</p>}

      {isLatestError && (
        <GlassCard className="mb-6 border-red-500/40 bg-red-500/10">
          <p className="text-red-300 text-sm">
            {extractErrorMessage(
              latestError,
              "No audit found yet. Run a new audit to get started."
            )}
          </p>
        </GlassCard>
      )}

      {latestAudit && (
        <>
          <GlassCard className="mb-6 flex flex-col sm:flex-row gap-6 items-center sm:items-start">
            <ScoreGauge score={latestAudit.overall_score} />
            <div className="flex-1 w-full">
              <h2 className="text-lg font-semibold text-white mb-3">
                Issues
              </h2>
              <IssueList issues={latestAudit.issues} />
            </div>
          </GlassCard>

          <GlassCard className="mb-6">
            <h2 className="text-lg font-semibold text-white mb-3">
              Score Trend
            </h2>
            <TrendChart reports={history ?? []} />
          </GlassCard>

          <GlassCard>
            <div className="flex items-center gap-2 mb-3">
              <h2 className="text-lg font-semibold text-white">Summary</h2>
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
                No AI summary yet. Try "Regenerate AI Insights".
              </p>
            )}
          </GlassCard>
        </>
      )}
    </PageWrapper>
  );
}
