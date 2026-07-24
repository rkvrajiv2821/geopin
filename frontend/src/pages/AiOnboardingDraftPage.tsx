import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { AnimatedInput } from "../components/ui/AnimatedInput";
import { AIDraftPreview } from "../components/onboarding/AIDraftPreview";
import {
  useApplyDraft,
  useApproveDraft,
  useGenerateDraft,
  useOnboardingDrafts,
} from "../hooks/useAiOnboarding";
import { extractErrorMessage } from "../lib/errors";
import type { AiOnboardingDraft, AiOnboardingQnaPair } from "../types/aiOnboarding";

/**
 * Route: /clients/:id/onboarding/ai-draft
 *
 * Lets a user generate an AI-drafted business description, categories, and
 * Q&A for a client's Google Business Profile, review/edit it, approve it,
 * and finally publish ("apply") it to Google.
 */
export default function AiOnboardingDraftPage() {
  const { id } = useParams<{ id: string }>();
  const clientId = id ? Number(id) : undefined;

  const { data: drafts, isLoading } = useOnboardingDrafts(clientId);
  const generateDraft = useGenerateDraft();
  const approveDraft = useApproveDraft();
  const applyDraft = useApplyDraft();

  const latestDraft: AiOnboardingDraft | undefined = drafts?.length
    ? [...drafts].sort(
        (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      )[0]
    : undefined;

  const [description, setDescription] = useState("");
  const [categoriesInput, setCategoriesInput] = useState("");
  const [qna, setQna] = useState<AiOnboardingQnaPair[]>([]);

  useEffect(() => {
    if (!latestDraft) return;
    setDescription(latestDraft.generated_description);
    setCategoriesInput(latestDraft.generated_categories.join(", "));
    setQna(latestDraft.generated_qna);
    // Only reset local edit state when a *different* draft loads (by id),
    // not on every refetch/edit of the same draft's fields.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latestDraft?.id]);

  if (!clientId) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <GlassCard className="max-w-md text-center">
          <p className="text-white/70">Missing client id.</p>
        </GlassCard>
      </PageWrapper>
    );
  }

  if (isLoading) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <p className="text-white/70">Loading...</p>
      </PageWrapper>
    );
  }

  const handleGenerate = (): void => {
    generateDraft.mutate(clientId);
  };

  const handleQuestionChange = (index: number, value: string): void => {
    setQna((prev) =>
      prev.map((pair, i) => (i === index ? { ...pair, question: value } : pair))
    );
  };

  const handleAnswerChange = (index: number, value: string): void => {
    setQna((prev) =>
      prev.map((pair, i) => (i === index ? { ...pair, answer: value } : pair))
    );
  };

  const handleRemoveQna = (index: number): void => {
    setQna((prev) => prev.filter((_, i) => i !== index));
  };

  const handleAddQna = (): void => {
    setQna((prev) => [...prev, { question: "", answer: "" }]);
  };

  const handleApprove = (): void => {
    if (!latestDraft) return;
    const edited_categories = categoriesInput
      .split(",")
      .map((c) => c.trim())
      .filter((c) => c.length > 0);

    approveDraft.mutate({
      draftId: latestDraft.id,
      data: {
        edited_description: description,
        edited_categories,
        edited_qna: qna,
      },
    });
  };

  const handleApply = (): void => {
    if (!latestDraft) return;
    if (
      !window.confirm(
        "This will publish the description and categories to Google Business Profile — you cannot undo this from GeoPin."
      )
    ) {
      return;
    }
    applyDraft.mutate(latestDraft.id);
  };

  return (
    <PageWrapper className="p-6 max-w-2xl mx-auto">
      <h1 className="text-2xl font-semibold text-white mb-6">
        AI Onboarding Assistant
      </h1>

      {!latestDraft && (
        <GlassCard className="text-center">
          <h2 className="text-lg font-semibold text-white mb-2">
            No AI draft yet
          </h2>
          <p className="text-white/60 mb-4">
            Generate an AI-drafted business description, categories, and Q&amp;A
            based on this client&apos;s profile.
          </p>
          {generateDraft.isError && (
            <p className="text-red-400 text-xs mb-2">
              {extractErrorMessage(
                generateDraft.error,
                "Failed to generate draft. Please try again."
              )}
            </p>
          )}
          <div className="flex justify-center">
            <GradientButton
              type="button"
              onClick={handleGenerate}
              disabled={generateDraft.isPending}
            >
              {generateDraft.isPending ? "Generating..." : "Generate with AI"}
            </GradientButton>
          </div>
        </GlassCard>
      )}

      {latestDraft && (
        <div className="flex flex-col gap-6">
          <AIDraftPreview draft={latestDraft} />

          {latestDraft.status === "draft" && (
            <GlassCard className="flex flex-col gap-4">
              <h2 className="text-lg font-semibold text-white">
                Review &amp; edit
              </h2>

              <div>
                <label className="block text-sm font-medium mb-1 text-white/80">
                  Description
                </label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={5}
                  className="w-full px-4 py-3 rounded-xl border-2 bg-white/5 outline-none transition-colors border-gray-200/40 focus:border-brand-500 text-white/90"
                />
              </div>

              <AnimatedInput
                label="Categories (comma-separated)"
                type="text"
                value={categoriesInput}
                onChange={(e) => setCategoriesInput(e.target.value)}
              />

              <div className="flex flex-col gap-4">
                <label className="block text-sm font-medium text-white/80">
                  Q&amp;A
                </label>
                {qna.map((pair, index) => (
                  <div
                    key={index}
                    className="flex flex-col gap-2 p-3 rounded-xl border border-white/10 bg-white/5"
                  >
                    <AnimatedInput
                      label="Question"
                      type="text"
                      value={pair.question}
                      onChange={(e) =>
                        handleQuestionChange(index, e.target.value)
                      }
                    />
                    <AnimatedInput
                      label="Answer"
                      type="text"
                      value={pair.answer}
                      onChange={(e) => handleAnswerChange(index, e.target.value)}
                    />
                    <button
                      type="button"
                      onClick={() => handleRemoveQna(index)}
                      className="self-start text-xs text-red-300 hover:text-red-200"
                    >
                      Remove
                    </button>
                  </div>
                ))}
                <button
                  type="button"
                  onClick={handleAddQna}
                  className="self-start text-sm text-brand-300 hover:text-brand-200 font-medium"
                >
                  + Add Q&amp;A pair
                </button>
              </div>

              {approveDraft.isError && (
                <p className="text-red-400 text-xs">
                  {extractErrorMessage(
                    approveDraft.error,
                    "Failed to approve draft. Please try again."
                  )}
                </p>
              )}

              <div>
                <GradientButton
                  type="button"
                  onClick={handleApprove}
                  disabled={approveDraft.isPending}
                >
                  {approveDraft.isPending ? "Approving..." : "Approve"}
                </GradientButton>
              </div>
            </GlassCard>
          )}

          {latestDraft.status === "approved" && (
            <GlassCard className="flex flex-col gap-3">
              <p className="text-white/70 text-sm">
                This will publish the description and categories to Google
                Business Profile — you cannot undo this from GeoPin.
              </p>
              {applyDraft.isError && (
                <p className="text-red-400 text-xs">
                  {extractErrorMessage(
                    applyDraft.error,
                    "Failed to apply draft. Please try again."
                  )}
                </p>
              )}
              <div>
                <GradientButton
                  type="button"
                  onClick={handleApply}
                  disabled={applyDraft.isPending}
                >
                  {applyDraft.isPending ? "Applying..." : "Apply to Google"}
                </GradientButton>
              </div>
            </GlassCard>
          )}

          {latestDraft.status === "applied" && (
            <GlassCard className="border-green-500/40 bg-green-500/10">
              <p className="text-green-200 text-sm">
                This draft has been applied to Google Business Profile.
              </p>
            </GlassCard>
          )}

          {latestDraft.status === "rejected" && (
            <GlassCard className="flex flex-col gap-3 text-center">
              <p className="text-white/60 text-sm">
                This draft was rejected. You can generate a new one.
              </p>
              {generateDraft.isError && (
                <p className="text-red-400 text-xs">
                  {extractErrorMessage(
                    generateDraft.error,
                    "Failed to generate draft. Please try again."
                  )}
                </p>
              )}
              <div className="flex justify-center">
                <GradientButton
                  type="button"
                  onClick={handleGenerate}
                  disabled={generateDraft.isPending}
                >
                  {generateDraft.isPending ? "Generating..." : "Generate new draft"}
                </GradientButton>
              </div>
            </GlassCard>
          )}
        </div>
      )}
    </PageWrapper>
  );
}
