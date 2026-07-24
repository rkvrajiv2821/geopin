import api from "./api";
import type { GbpLocation } from "../types/gbpLocation";

/**
 * Typed wrappers around the /gbp/* endpoints. Components should call these
 * (directly, or via the hooks in hooks/useGbpLocations.ts) rather than
 * hitting `api` directly.
 */

export interface UpdateGbpLocationPayload {
  business_name?: string;
  primary_category?: string;
  additional_categories?: string[];
}

interface GbpConnectUrlResponse {
  authorization_url: string;
}

export async function listLocations(
  clientId: number | string
): Promise<GbpLocation[]> {
  const { data } = await api.get<GbpLocation[]>("/gbp/locations", {
    params: { client_id: clientId },
  });
  return data;
}

export async function getLocation(id: number | string): Promise<GbpLocation> {
  const { data } = await api.get<GbpLocation>(`/gbp/locations/${id}`);
  return data;
}

export async function updateLocation(
  id: number | string,
  data: UpdateGbpLocationPayload
): Promise<GbpLocation> {
  const { data: location } = await api.put<GbpLocation>(
    `/gbp/locations/${id}`,
    data
  );
  return location;
}

export async function syncLocation(id: number | string): Promise<GbpLocation> {
  const { data } = await api.post<GbpLocation>(`/gbp/locations/${id}/sync`);
  return data;
}

/** Fetches the Google OAuth consent URL for connecting a client's GBP account. */
export async function getGbpConnectUrl(
  clientBusinessId: number | string
): Promise<string> {
  const { data } = await api.get<GbpConnectUrlResponse>("/gbp/oauth/connect", {
    params: { client_business_id: clientBusinessId },
  });
  return data.authorization_url;
}

export async function disconnectToken(tokenId: number | string): Promise<void> {
  await api.delete(`/gbp/oauth/${tokenId}`);
}
