import { useSyncLocation } from "../../hooks/useGbpLocations";
import { GlassCard } from "../ui/GlassCard";
import { GradientButton } from "../ui/GradientButton";
import { cn } from "../../lib/utils";
import { extractErrorMessage } from "../../lib/errors";
import type {
  GbpLocation,
  GbpSyncStatus,
  GbpVerificationStatus,
} from "../../types/gbpLocation";

const VERIFICATION_BADGE: Record<GbpVerificationStatus, string> = {
  verified: "bg-green-500/20 text-green-300 border-green-500/40",
  pending: "bg-yellow-500/20 text-yellow-300 border-yellow-500/40",
  unverified: "bg-red-500/20 text-red-300 border-red-500/40",
  suspended: "bg-red-500/20 text-red-300 border-red-500/40",
};

const VERIFICATION_LABEL: Record<GbpVerificationStatus, string> = {
  verified: "Verified",
  pending: "Pending verification",
  unverified: "Unverified",
  suspended: "Suspended",
};

const SYNC_BADGE: Record<GbpSyncStatus, string> = {
  connected: "bg-green-500/20 text-green-300 border-green-500/40",
  syncing: "bg-blue-500/20 text-blue-300 border-blue-500/40",
  error: "bg-red-500/20 text-red-300 border-red-500/40",
  not_connected: "bg-white/10 text-white/60 border-white/20",
};

const SYNC_LABEL: Record<GbpSyncStatus, string> = {
  connected: "Connected",
  syncing: "Syncing…",
  error: "Sync error",
  not_connected: "Not connected",
};

/** Formats an ISO timestamp as a short absolute date/time, or a fallback. */
function formatLastSynced(value: string | null): string {
  if (!value) return "Never synced";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Never synced";
  return `Last synced ${date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  })}`;
}

interface LocationCardProps {
  location: GbpLocation;
}

/**
 * Displays a single connected GBP location with its verification/sync
 * status and a manual "Sync now" action.
 */
export function LocationCard({ location }: LocationCardProps) {
  const syncLocation = useSyncLocation();

  const handleSync = (): void => {
    syncLocation.mutate(location.id);
  };

  const isSyncing = syncLocation.isPending || location.sync_status === "syncing";

  return (
    <GlassCard className="flex flex-col gap-3">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold text-white">
            {location.business_name}
          </h3>
          <p className="text-white/60 text-sm">{location.primary_category}</p>
        </div>
        {location.is_primary && (
          <span className="shrink-0 text-xs font-medium px-2 py-1 rounded-full bg-brand-500/20 text-brand-200 border border-brand-500/40">
            Primary
          </span>
        )}
      </div>

      {location.additional_categories.length > 0 && (
        <p className="text-white/50 text-xs">
          Also listed under: {location.additional_categories.join(", ")}
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        <span
          className={cn(
            "text-xs font-medium px-2 py-1 rounded-full border",
            VERIFICATION_BADGE[location.verification_status]
          )}
        >
          {VERIFICATION_LABEL[location.verification_status]}
        </span>
        <span
          className={cn(
            "text-xs font-medium px-2 py-1 rounded-full border",
            SYNC_BADGE[location.sync_status]
          )}
        >
          {SYNC_LABEL[location.sync_status]}
        </span>
      </div>

      <p className="text-white/40 text-xs">
        {formatLastSynced(location.last_synced_at)}
      </p>

      {syncLocation.isError && (
        <p className="text-red-400 text-xs">
          {extractErrorMessage(syncLocation.error, "Sync failed. Please try again.")}
        </p>
      )}

      <div>
        <GradientButton
          type="button"
          onClick={handleSync}
          disabled={isSyncing}
          className="text-sm px-4 py-2"
        >
          {isSyncing ? "Syncing..." : "Sync now"}
        </GradientButton>
      </div>
    </GlassCard>
  );
}
