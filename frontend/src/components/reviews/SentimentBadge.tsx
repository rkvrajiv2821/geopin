import { cn } from "../../lib/utils";
import type { ReviewSentiment } from "../../types/review";

type SentimentKey = ReviewSentiment | "unknown";

const SENTIMENT_BADGE: Record<SentimentKey, string> = {
  positive: "bg-green-500/20 text-green-300 border-green-500/40",
  neutral: "bg-white/10 text-white/60 border-white/20",
  negative: "bg-red-500/20 text-red-300 border-red-500/40",
  unknown: "bg-white/10 text-white/60 border-white/20",
};

const SENTIMENT_LABEL: Record<SentimentKey, string> = {
  positive: "Positive",
  neutral: "Neutral",
  negative: "Negative",
  unknown: "Not analyzed",
};

interface SentimentBadgeProps {
  sentiment: ReviewSentiment | null;
}

/** Small colored pill showing a review's AI-assigned sentiment. */
export function SentimentBadge({ sentiment }: SentimentBadgeProps) {
  const key: SentimentKey = sentiment ?? "unknown";

  return (
    <span
      className={cn(
        "text-xs font-medium px-2 py-1 rounded-full border",
        SENTIMENT_BADGE[key]
      )}
    >
      {SENTIMENT_LABEL[key]}
    </span>
  );
}
