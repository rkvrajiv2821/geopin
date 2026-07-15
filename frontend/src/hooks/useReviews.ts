import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { UseQueryResult } from "@tanstack/react-query";
import * as reviewService from "../services/reviewService";
import type { Review, ReviewFilters, ReviewReply } from "../types/review";

/** Query key factory so mutations can invalidate a specific location's reviews. */
export function reviewsQueryKey(
  locationId: number | string,
  filters?: ReviewFilters
) {
  return ["reviews", String(locationId), filters ?? {}] as const;
}

/** Query key factory for a single review. */
export function reviewQueryKey(id: number | string) {
  return ["review", String(id)] as const;
}

/**
 * Fetches the reviews for a GBP location, optionally filtered by reply
 * status/sentiment. `locationId` is typically resolved from the client's
 * GBP locations and may be undefined while that's still loading; the
 * query stays disabled until it's set.
 */
export function useReviews(
  locationId: number | undefined,
  filters?: ReviewFilters
): UseQueryResult<Review[]> {
  return useQuery({
    queryKey: reviewsQueryKey(locationId ?? "", filters),
    queryFn: () => reviewService.listReviews(locationId as number, filters),
    enabled: locationId !== undefined,
  });
}

/** GET /reviews/{id} */
export function useReview(id: number | undefined): UseQueryResult<Review> {
  return useQuery({
    queryKey: reviewQueryKey(id ?? ""),
    queryFn: () => reviewService.getReview(id as number),
    enabled: id !== undefined,
  });
}

/**
 * Triggers a re-sync of a location's reviews against Google. On success,
 * invalidates that location's reviews list so the UI reflects the fresh
 * data.
 */
export function useSyncReviews() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (locationId: number) => reviewService.syncReviews(locationId),
    onSuccess: (_reviews, locationId) => {
      queryClient.invalidateQueries({
        queryKey: ["reviews", String(locationId)],
      });
    },
  });
}

/** Invalidates the single review and any reviews-list queries after a reply mutation. */
function invalidateReplyQueries(
  queryClient: ReturnType<typeof useQueryClient>,
  reply: ReviewReply
): void {
  queryClient.invalidateQueries({ queryKey: reviewQueryKey(reply.review_id) });
  queryClient.invalidateQueries({ queryKey: ["reviews"] });
}

/** POST /ai/reviews/{review_id}/draft-reply */
export function useDraftReply() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (reviewId: number) => reviewService.draftReply(reviewId),
    onSuccess: (reply) => invalidateReplyQueries(queryClient, reply),
  });
}

/** PUT /reviews/{id}/reply */
export function useEditReply() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      reviewId,
      editedText,
    }: {
      reviewId: number;
      editedText: string;
    }) => reviewService.editReply(reviewId, editedText),
    onSuccess: (reply) => invalidateReplyQueries(queryClient, reply),
  });
}

/** POST /reviews/{id}/reply/approve */
export function useApproveReply() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (reviewId: number) => reviewService.approveReply(reviewId),
    onSuccess: (reply) => invalidateReplyQueries(queryClient, reply),
  });
}

/** POST /reviews/{id}/reply/reject */
export function useRejectReply() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (reviewId: number) => reviewService.rejectReply(reviewId),
    onSuccess: (reply) => invalidateReplyQueries(queryClient, reply),
  });
}

/** POST /reviews/{id}/reply/send */
export function useSendReply() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (reviewId: number) => reviewService.sendReply(reviewId),
    onSuccess: (reply) => invalidateReplyQueries(queryClient, reply),
  });
}
