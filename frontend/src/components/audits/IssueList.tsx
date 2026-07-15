import { cn } from "../../lib/utils";
import type { AuditIssue, AuditIssueSeverity } from "../../types/audit";

const SEVERITY_BADGE: Record<AuditIssueSeverity, string> = {
  high: "bg-red-500/20 text-red-300 border-red-500/40",
  medium: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  low: "bg-white/10 text-white/60 border-white/20",
};

const SEVERITY_LABEL: Record<AuditIssueSeverity, string> = {
  high: "High",
  medium: "Medium",
  low: "Low",
};

const SEVERITY_ORDER: Record<AuditIssueSeverity, number> = {
  high: 0,
  medium: 1,
  low: 2,
};

interface IssueListProps {
  issues: AuditIssue[];
}

/**
 * Renders an audit's issues as severity-ordered rows (high first), each
 * with a severity badge, the issue message as the headline, and the
 * recommendation shown as muted/italic supporting text.
 */
export function IssueList({ issues }: IssueListProps) {
  if (issues.length === 0) {
    return <p className="text-white/60 text-sm">No issues found.</p>;
  }

  const sorted = [...issues].sort(
    (a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity]
  );

  return (
    <ul className="flex flex-col gap-3">
      {sorted.map((issue, index) => (
        <li
          key={`${issue.code}-${index}`}
          className="rounded-xl border border-white/10 bg-white/5 p-3"
        >
          <div className="flex items-start justify-between gap-3">
            <p className="text-white/90 text-sm font-medium">{issue.message}</p>
            <span
              className={cn(
                "shrink-0 text-xs font-medium px-2 py-1 rounded-full border",
                SEVERITY_BADGE[issue.severity]
              )}
            >
              {SEVERITY_LABEL[issue.severity]}
            </span>
          </div>
          <p className="text-white/50 text-xs italic mt-1">
            {issue.recommendation}
          </p>
        </li>
      ))}
    </ul>
  );
}
