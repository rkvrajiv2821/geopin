import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as onboardingService from "../services/onboardingService";
import type { OnboardingInvite } from "../types/onboarding";

/** GET /onboarding/invites?client_id={id} */
export function useInvites(clientId: number | undefined) {
  return useQuery<OnboardingInvite[]>({
    queryKey: ["onboarding-invites", clientId],
    queryFn: () => onboardingService.listInvites(clientId as number),
    enabled: clientId !== undefined,
  });
}

/** POST /onboarding/invites */
export function useCreateInvite(clientId: number | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (email: string) =>
      onboardingService.createInvite(clientId as number, email),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["onboarding-invites", clientId],
      });
    },
  });
}
