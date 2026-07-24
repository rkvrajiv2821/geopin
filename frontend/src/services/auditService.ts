import api from "./api";
import type { AuditReport } from "../types/audit";

/**
 * Typed wrappers around the /audits and /ai/audits endpoints. Components
 * should call these (via the useAudits hooks) rather than hitting `api`
 * directly.
 */

export async function runAudit(locationId: number): Promise<AuditReport> {
  const { data } = await api.post<AuditReport>(`/audits/${locationId}/run`);
  return data;
}

export async function listAudits(locationId: number): Promise<AuditReport[]> {
  const { data } = await api.get<AuditReport[]>(`/audits/${locationId}`);
  return data;
}

export async function getLatestAudit(locationId: number): Promise<AuditReport> {
  const { data } = await api.get<AuditReport>(`/audits/${locationId}/latest`);
  return data;
}

export async function getAuditReport(id: number): Promise<AuditReport> {
  const { data } = await api.get<AuditReport>(`/audits/reports/${id}`);
  return data;
}

export async function regenerateInsights(
  locationId: number
): Promise<AuditReport> {
  const { data } = await api.post<AuditReport>(
    `/ai/audits/${locationId}/generate-insights`
  );
  return data;
}
