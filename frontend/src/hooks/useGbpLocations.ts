import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { UseQueryResult } from "@tanstack/react-query";
import * as gbpService from "../services/gbpService";
import type { GbpLocation } from "../types/gbpLocation";

/** Query key factory so mutations can invalidate a specific client's locations. */
export function gbpLocationsQueryKey(clientId: number | string) {
  return ["gbp-locations", String(clientId)] as const;
}

/**
 * Fetches the GBP locations connected to a client business.
 * `clientId` is typically a route param and may be undefined while the
 * route is still resolving; the query stays disabled until it's set.
 */
export function useGbpLocations(
  clientId: number | string | undefined
): UseQueryResult<GbpLocation[]> {
  return useQuery({
    queryKey: gbpLocationsQueryKey(clientId ?? ""),
    queryFn: () => gbpService.listLocations(clientId as number | string),
    enabled: clientId !== undefined && clientId !== "",
  });
}

/**
 * Triggers a re-sync of a single GBP location against Google. On success,
 * invalidates that location's client's locations list so the UI reflects
 * the fresh sync_status/last_synced_at.
 */
export function useSyncLocation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (locationId: number | string) =>
      gbpService.syncLocation(locationId),
    onSuccess: (updatedLocation: GbpLocation) => {
      queryClient.invalidateQueries({
        queryKey: gbpLocationsQueryKey(updatedLocation.client_business_id),
      });
    },
  });
}
