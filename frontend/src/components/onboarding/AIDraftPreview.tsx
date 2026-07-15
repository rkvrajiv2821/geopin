import { GlassCard } from "../ui/GlassCard";
import { cn } from "../../lib/utils";
import type {
  AiOnboardingDraft,
  AiOnboardingDraftStatus,
} from "../../types/aiOnboarding";

const STATUS_BADGE: Record<AiOnboardingDraftStatus, string> = {
  draft: "bg-white/10 text-white/60 border-white/20",
  approved: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  applied: "bg-green-500/20 text-green-300 border-green-500/40",
  rejected: "bg-red-500/20 text-red-300 border-red-500/40",
};

const STATUS_LABEL: Record<AiOnboardingDraftStatus, string> = {
  draft: "Draft",
  approved: "Approved",
  applied: "Applied",
  rejected: "Rejected",
};

interface AIDraftPreviewProps {
  draft: AiOnboardingDraft;
}

/**
 * Read-only preview of an AI-generated onboarding draft: status, generated
 * description, categories, and Q&A pairs. Pure display component — the
 * parent page owns any action buttons (approve/apply/edit).
 */
export function AIDraftPreview({ draft }: AIDraftPreviewProps) {
  return (
    <GlassCard className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-4">
        <h3 className="text-lg font-semibold text-white">
          {draft.input_summary.business_name ?? "AI onboarding draft"}
        </h3>
        <span
          className={cn(
            "shrink-0 text-xs font-medium px-2 py-1 rounded-full border",
            STATUS_BADGE[draft.status]
          )}
        >
          {STATUS_LABEL[draft.status]}
        </span>
      </div>

      <div>
        <h4 className="text-sm font-medium text-white/70 mb-1">
          Generated description
        </h4>
        <p className="text-white/90 text-sm whitespace-pre-wrap">
          {draft.generated_description}
        </p>
      </div>

      {draft.generated_categories.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-white/70 mb-2">
            Categories
          </h4>
          <div className="flex flex-wrap gap-2">
            {draft.generated_categories.map((category) => (
              <span
                key={category}
                className="text-xs font-medium px-2 py-1 rounded-full bg-brand-500/20 text-brand-200 border border-brand-500/40"
              >
                {category}
              </span>
            ))}
          </div>
        </div>
      )}

      {draft.generated_qna.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-white/70 mb-2">Q&amp;A</h4>
          <dl className="flex flex-col gap-3">
            {draft.generated_qna.map((pair, index) => (
              <div key={index}>
                <dt className="text-sm text-white/80 font-medium">
                  {pair.question}
                </dt>
                <dd className="text-sm text-white/60 mt-0.5">
                  {pair.answer}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </GlassCard>
  );
}
