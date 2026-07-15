import api from "./api";
import type { Review, ReviewFilters, ReviewReply } from "../types/review";

/**
 * Typed wrappers around the /reviews and /ai/reviews endpoints. Components
 * should call these (via the useReviews hooks) rather than hitting `api`
 * directly.
 */

export async function listReviews(
  locationId: number,
  filters?: ReviewFilters
): Promise<Review[]> {
  const { data } = await api.get<Review[]>("/reviews", {
    params: {
      location_id: locationId,
      status: filters?.status,
      sentiment: filters?.sentiment,
    },
  });
  return data;
}

export async function getReview(id: number): Promise<Review> {
  const { data } = await api.get<Review>(`/reviews/${id}`);
  return data;
}

export async function syncReviews(locationId: number): Promise<Review[]> {
  const { data } = await api.post<Review[]>("/reviews/sync", null, {
    params: { location_id: locationId },
  });
  return data;
}

export async function draftReply(reviewId: number): Promise<ReviewReply> {
  const { data } = await api.post<ReviewReply>(
    `/ai/reviews/${reviewId}/draft-reply`
  );
  return data;
}

export async function editReply(
  reviewId: number,
  editedText: string
): Promise<ReviewReply> {
  const { data } = await api.put<ReviewReply>(`/reviews/${reviewId}/reply`, {
    edited_text: editedText,
  });
  return data;
}

export async function approveReply(reviewId: number): Promise<ReviewReply> {
  const { data } = await api.post<ReviewReply>(
    `/reviews/${reviewId}/reply/approve`
  );
  return data;
}

export async function rejectReply(reviewId: number): Promise<ReviewReply> {
  const { data } = await api.post<ReviewReply>(
    `/reviews/${reviewId}/reply/reject`
  );
  return data;
}

export async function sendReply(reviewId: number): Promise<ReviewReply> {
  const { data } = await api.post<ReviewReply>(
    `/reviews/${reviewId}/reply/send`
  );
  return data;
}
