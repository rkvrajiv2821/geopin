import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { UseQueryResult } from "@tanstack/react-query";
import * as auditService from "../services/auditService";
import type { AuditReport } from "../types/audit";

/** Query key factories so mutations can invalidate a specific location's audits. */
export function auditHistoryQueryKey(locationId: number | string) {
  return ["audits", String(locationId)] as const;
}

export function auditLatestQueryKey(locationId: number | string) {
  return ["audit-latest", String(locationId)] as const;
}

export function auditReportQueryKey(id: number | string) {
  return ["audit-report", String(id)] as const;
}

/**
 * Fetches the full audit history (oldest-to-newest as returned by the API)
 * for a GBP location. `locationId` is typically resolved from a client's
 * connected locations and may be undefined while that's still resolving.
 */
export function useAuditHistory(
  locationId: number | string | undefined
): UseQueryResult<AuditReport[]> {
  return useQuery({
    queryKey: auditHistoryQueryKey(locationId ?? ""),
    queryFn: () => auditService.listAudits(Number(locationId)),
    enabled: locationId !== undefined && locationId !== "",
  });
}

/** Fetches the most recent audit report for a GBP location. */
export function useLatestAudit(
  locationId: number | string | undefined
): UseQueryResult<AuditReport> {
  return useQuery({
    queryKey: auditLatestQueryKey(locationId ?? ""),
    queryFn: () => auditService.getLatestAudit(Number(locationId)),
    enabled: locationId !== undefined && locationId !== "",
  });
}

/** Fetches a single audit report by its id. */
export function useAuditReport(
  id: number | string | undefined
): UseQueryResult<AuditReport> {
  return useQuery({
    queryKey: auditReportQueryKey(id ?? ""),
    queryFn: () => auditService.getAuditReport(Number(id)),
    enabled: id !== undefined && id !== "",
  });
}

/**
 * Triggers a fresh audit run for a GBP location. On success, invalidates
 * that location's audit history and latest-audit queries so the UI
 * reflects the new report.
 */
export function useRunAudit() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (locationId: number) => auditService.runAudit(locationId),
    onSuccess: (report: AuditReport) => {
      queryClient.invalidateQueries({
        queryKey: auditHistoryQueryKey(report.gbp_location_id),
      });
      queryClient.invalidateQueries({
        queryKey: auditLatestQueryKey(report.gbp_location_id),
      });
    },
  });
}

/**
 * Regenerates the AI-generated summary/insights for a GBP location's
 * latest audit. On success, invalidates that location's audit history
 * and latest-audit queries so the UI reflects the refreshed summary.
 */
export function useRegenerateInsights() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (locationId: number) =>
      auditService.regenerateInsights(locationId),
    onSuccess: (report: AuditReport) => {
      queryClient.invalidateQueries({
        queryKey: auditHistoryQueryKey(report.gbp_location_id),
      });
      queryClient.invalidateQueries({
        queryKey: auditLatestQueryKey(report.gbp_location_id),
      });
    },
  });
}
