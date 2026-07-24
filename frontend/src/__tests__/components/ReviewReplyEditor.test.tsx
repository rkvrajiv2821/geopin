import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ReviewReplyEditor } from "../../components/reviews/ReviewReplyEditor";
import * as reviewService from "../../services/reviewService";
import type { Review, ReviewReply } from "../../types/review";

/**
 * ReviewReplyEditor is the UI half of the two-gate rule (PRP KEY DESIGN
 * CONSTRAINT #1): a review reply must be approved before it can be sent,
 * and sending it is a separate, deliberate, confirmed action. These tests
 * assert the component never renders a "send" affordance for a reply that
 * isn't approved yet, and that sending always goes through
 * window.confirm first.
 */

vi.mock("../../services/reviewService");

function renderWithQueryClient(review: Review) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ReviewReplyEditor review={review} />
    </QueryClientProvider>
  );
}

function makeReply(overrides: Partial<ReviewReply>): ReviewReply {
  return {
    id: 1,
    review_id: 100,
    draft_text: "Thanks for the kind words!",
    edited_text: null,
    final_text: null,
    status: "pending_approval",
    drafted_by: "ai",
    approved_by_user_id: null,
    approved_at: null,
    sent_at: null,
    google_reply_synced: false,
    error_message: null,
    ...overrides,
  };
}

function makeReview(reply: ReviewReply | null): Review {
  return {
    id: 100,
    gbp_location_id: 1,
    google_review_id: "reviews/1",
    reviewer_name: "Alice",
    reviewer_photo_url: null,
    rating: 5,
    comment: "Great service!",
    review_time: "2026-01-01T00:00:00Z",
    sentiment: "positive",
    sentiment_score: null,
    tags: null,
    is_replied: false,
    synced_at: "2026-01-01T00:00:00Z",
    reply,
  };
}

describe("ReviewReplyEditor — the approve-then-send gate", () => {
  beforeEach(() => {
    // vi.restoreAllMocks() only resets vi.spyOn()-based spies (e.g.
    // window.confirm below); it does NOT clear call history on the
    // vi.mock()-based reviewService mocks, so that's cleared separately.
    vi.restoreAllMocks();
    vi.clearAllMocks();
  });

  it("shows only Approve/Reject for a pending_approval reply — no way to send an unapproved reply", () => {
    const review = makeReview(makeReply({ status: "pending_approval" }));
    renderWithQueryClient(review);

    expect(screen.getByRole("button", { name: /approve/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /reject/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /send to google/i })).not.toBeInTheDocument();
  });

  it("shows only Send for an approved reply, and sending requires confirmation before calling the API", async () => {
    const review = makeReview(makeReply({ status: "approved" }));
    const sendReplySpy = vi.mocked(reviewService.sendReply).mockResolvedValue(
      makeReply({ status: "sent" })
    );
    const confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(true);

    renderWithQueryClient(review);

    expect(screen.queryByRole("button", { name: /approve/i })).not.toBeInTheDocument();
    const sendButton = screen.getByRole("button", { name: /send to google/i });

    fireEvent.click(sendButton);

    expect(confirmSpy).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(sendReplySpy).toHaveBeenCalledWith(review.id));
  });

  it("does not call sendReply if the user cancels the confirmation dialog", () => {
    const review = makeReview(makeReply({ status: "approved" }));
    const sendReplySpy = vi.mocked(reviewService.sendReply).mockResolvedValue(
      makeReply({ status: "sent" })
    );
    vi.spyOn(window, "confirm").mockReturnValue(false);

    renderWithQueryClient(review);
    fireEvent.click(screen.getByRole("button", { name: /send to google/i }));

    expect(sendReplySpy).not.toHaveBeenCalled();
  });

  it("renders AI-sourced reply text as plain text, never via dangerouslySetInnerHTML markup injection", () => {
    const maliciousText = "<img src=x onerror=alert(1)>Nice place!";
    const review = makeReview(
      makeReply({ status: "sent", final_text: maliciousText })
    );
    renderWithQueryClient(review);

    // The raw string is rendered as visible text content, not parsed as HTML.
    expect(screen.getByText(maliciousText)).toBeInTheDocument();
    expect(document.querySelector("img")).not.toBeInTheDocument();
  });

  it("offers no send affordance at all when there is no reply yet — only drafting", () => {
    const review = makeReview(null);
    renderWithQueryClient(review);

    expect(screen.getByRole("button", { name: /draft ai reply/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /send to google/i })).not.toBeInTheDocument();
  });
});
