import { useEffect, useState } from "react";
import { GlassCard } from "../ui/GlassCard";
import { GradientButton } from "../ui/GradientButton";
import { cn } from "../../lib/utils";
import { extractErrorMessage } from "../../lib/errors";
import {
  useApproveReply,
  useDraftReply,
  useEditReply,
  useRejectReply,
  useSendReply,
} from "../../hooks/useReviews";
import type { Review } from "../../types/review";

const SEND_CONFIRM_MESSAGE =
  "This will post the reply publicly to this review on Google — you cannot unpublish it from GeoPin. Continue?";

interface ReviewReplyEditorProps {
  review: Review;
}

/**
 * Drives the full AI reply lifecycle for a single review: drafting,
 * editing, approving/rejecting, and sending to Google. Renders a
 * different action set depending on the reply's current status.
 *
 * AI-sourced text (draft_text/edited_text/final_text) is always rendered
 * as plain text — never via dangerouslySetInnerHTML.
 */
export function ReviewReplyEditor({ review }: ReviewReplyEditorProps) {
  const draftReply = useDraftReply();
  const editReply = useEditReply();
  const approveReply = useApproveReply();
  const rejectReply = useRejectReply();
  const sendReply = useSendReply();

  const reply = review.reply;
  const [text, setText] = useState(reply?.edited_text ?? reply?.draft_text ?? "");

  useEffect(() => {
    setText(reply?.edited_text ?? reply?.draft_text ?? "");
  }, [reply?.id, reply?.edited_text, reply?.draft_text]);

  const handleDraft = (): void => {
    draftReply.mutate(review.id);
  };

  const handleSaveEdit = (): void => {
    if (!reply) return;
    if (text === (reply.edited_text ?? reply.draft_text)) return;
    editReply.mutate({ reviewId: review.id, editedText: text });
  };

  const handleApprove = (): void => {
    approveReply.mutate(review.id);
  };

  const handleReject = (): void => {
    rejectReply.mutate(review.id);
  };

  const handleSend = (): void => {
    if (!window.confirm(SEND_CONFIRM_MESSAGE)) return;
    sendReply.mutate(review.id);
  };

  if (!reply) {
    return (
      <GlassCard className="flex flex-col gap-3">
        <h3 className="text-lg font-semibold text-white">Reply</h3>
        <p className="text-white/60 text-sm">
          No reply has been drafted for this review yet.
        </p>
        {draftReply.isError && (
          <p className="text-red-400 text-xs">
            {extractErrorMessage(draftReply.error, "Failed to draft a reply. Please try again.")}
          </p>
        )}
        <div>
          <GradientButton
            type="button"
            onClick={handleDraft}
            disabled={draftReply.isPending}
            className="text-sm px-4 py-2"
          >
            {draftReply.isPending ? "Drafting..." : "Draft AI Reply"}
          </GradientButton>
        </div>
      </GlassCard>
    );
  }

  if (reply.status === "draft" || reply.status === "pending_approval") {
    const isSaving = editReply.isPending;
    const isDeciding = approveReply.isPending || rejectReply.isPending;

    return (
      <GlassCard className="flex flex-col gap-3">
        <h3 className="text-lg font-semibold text-white">Reply (pending approval)</h3>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          onBlur={handleSaveEdit}
          rows={5}
          className={cn(
            "w-full rounded-xl bg-white/10 border border-white/20 p-3 text-sm text-white",
            "placeholder:text-white/40 focus:outline-none focus:ring-2 focus:ring-brand-500/60"
          )}
          disabled={isSaving}
        />
        {isSaving && <p className="text-white/40 text-xs">Saving edit...</p>}
        {editReply.isError && (
          <p className="text-red-400 text-xs">
            {extractErrorMessage(editReply.error, "Failed to save your edit. Please try again.")}
          </p>
        )}
        {(approveReply.isError || rejectReply.isError) && (
          <p className="text-red-400 text-xs">
            {extractErrorMessage(
              approveReply.error ?? rejectReply.error,
              "Failed to update the reply. Please try again."
            )}
          </p>
        )}
        <div className="flex gap-3">
          <GradientButton
            type="button"
            onClick={handleApprove}
            disabled={isDeciding}
            className="text-sm px-4 py-2"
          >
            {approveReply.isPending ? "Approving..." : "Approve"}
          </GradientButton>
          <button
            type="button"
            onClick={handleReject}
            disabled={isDeciding}
            className="px-4 py-2 rounded-full text-sm font-medium text-red-300 border border-red-400/40 hover:bg-red-500/10 disabled:opacity-50 transition-colors"
          >
            {rejectReply.isPending ? "Rejecting..." : "Reject"}
          </button>
        </div>
      </GlassCard>
    );
  }

  if (reply.status === "approved") {
    return (
      <GlassCard className="flex flex-col gap-3">
        <h3 className="text-lg font-semibold text-white">Reply (approved)</h3>
        <p className="text-white/80 text-sm whitespace-pre-wrap">
          {reply.edited_text ?? reply.draft_text}
        </p>
        {sendReply.isError && (
          <p className="text-red-400 text-xs">
            {extractErrorMessage(sendReply.error, "Failed to send the reply. Please try again.")}
          </p>
        )}
        <div>
          <GradientButton
            type="button"
            onClick={handleSend}
            disabled={sendReply.isPending}
            className="text-sm px-4 py-2"
          >
            {sendReply.isPending ? "Sending..." : "Send to Google"}
          </GradientButton>
        </div>
      </GlassCard>
    );
  }

  if (reply.status === "sent") {
    return (
      <GlassCard className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-4">
          <h3 className="text-lg font-semibold text-white">Reply</h3>
          <span className="text-xs font-medium px-2 py-1 rounded-full border bg-green-500/20 text-green-300 border-green-500/40">
            Sent
          </span>
        </div>
        <p className="text-white/80 text-sm whitespace-pre-wrap">
          {reply.final_text ?? reply.edited_text ?? reply.draft_text}
        </p>
      </GlassCard>
    );
  }

  if (reply.status === "failed") {
    return (
      <GlassCard className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-4">
          <h3 className="text-lg font-semibold text-white">Reply</h3>
          <span className="text-xs font-medium px-2 py-1 rounded-full border bg-red-500/20 text-red-300 border-red-500/40">
            Failed to send
          </span>
        </div>
        <p className="text-white/80 text-sm whitespace-pre-wrap">
          {reply.edited_text ?? reply.draft_text}
        </p>
        {reply.error_message && (
          <p className="text-red-400 text-xs">{reply.error_message}</p>
        )}
        {sendReply.isError && (
          <p className="text-red-400 text-xs">
            {extractErrorMessage(sendReply.error, "Failed to send the reply. Please try again.")}
          </p>
        )}
        <div>
          <GradientButton
            type="button"
            onClick={handleSend}
            disabled={sendReply.isPending}
            className="text-sm px-4 py-2"
          >
            {sendReply.isPending ? "Sending..." : "Retry send"}
          </GradientButton>
        </div>
      </GlassCard>
    );
  }

  // status === "rejected"
  return (
    <GlassCard className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-4">
        <h3 className="text-lg font-semibold text-white">Reply</h3>
        <span className="text-xs font-medium px-2 py-1 rounded-full border bg-red-500/20 text-red-300 border-red-500/40">
          Rejected
        </span>
      </div>
      <p className="text-white/60 text-sm">
        This reply was rejected. You can draft a new AI reply below.
      </p>
      {draftReply.isError && (
        <p className="text-red-400 text-xs">
          {extractErrorMessage(draftReply.error, "Failed to draft a reply. Please try again.")}
        </p>
      )}
      <div>
        <GradientButton
          type="button"
          onClick={handleDraft}
          disabled={draftReply.isPending}
          className="text-sm px-4 py-2"
        >
          {draftReply.isPending ? "Drafting..." : "Draft AI Reply"}
        </GradientButton>
      </div>
    </GlassCard>
  );
}
