import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { UseQueryResult } from "@tanstack/react-query";
import * as aiOnboardingService from "../services/aiOnboardingService";
import type {
  AiOnboardingApproveInput,
  AiOnboardingDraft,
} from "../types/aiOnboarding";

/** Query key factory so mutations can invalidate a specific client's drafts. */
export function aiOnboardingDraftsQueryKey(clientBusinessId: number | string) {
  return ["ai-onboarding-drafts", String(clientBusinessId)] as const;
}

/**
 * Fetches the AI onboarding drafts generated for a client business.
 * `clientBusinessId` is typically a route param and may be undefined while
 * the route is still resolving; the query stays disabled until it's set.
 */
export function useOnboardingDrafts(
  clientBusinessId: number | string | undefined
): UseQueryResult<AiOnboardingDraft[]> {
  return useQuery({
    queryKey: aiOnboardingDraftsQueryKey(clientBusinessId ?? ""),
    queryFn: () =>
      aiOnboardingService.listDrafts(Number(clientBusinessId)),
    enabled: clientBusinessId !== undefined && clientBusinessId !== "",
  });
}

/**
 * Generates a new AI onboarding draft for a client business. On success,
 * invalidates that client's drafts list so the new draft appears.
 */
export function useGenerateDraft() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (clientBusinessId: number) =>
      aiOnboardingService.generateDraft(clientBusinessId),
    onSuccess: (draft: AiOnboardingDraft) => {
      queryClient.invalidateQueries({
        queryKey: aiOnboardingDraftsQueryKey(draft.client_business_id),
      });
    },
  });
}

/**
 * Approves a draft, optionally with edits. On success, invalidates that
 * draft's client's drafts list so the UI reflects the updated status.
 */
export function useApproveDraft() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      draftId,
      data,
    }: {
      draftId: number;
      data: AiOnboardingApproveInput;
    }) => aiOnboardingService.approveDraft(draftId, data),
    onSuccess: (draft: AiOnboardingDraft) => {
      queryClient.invalidateQueries({
        queryKey: aiOnboardingDraftsQueryKey(draft.client_business_id),
      });
    },
  });
}

/**
 * Applies an approved draft to the client's live Google Business Profile.
 * On success, invalidates that draft's client's drafts list.
 */
export function useApplyDraft() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (draftId: number) => aiOnboardingService.applyDraft(draftId),
    onSuccess: (draft: AiOnboardingDraft) => {
      queryClient.invalidateQueries({
        queryKey: aiOnboardingDraftsQueryKey(draft.client_business_id),
      });
    },
  });
}
