import { useNavigate } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { AnimatedList } from "../components/ui/AnimatedList";
import { extractErrorMessage } from "../lib/errors";
import { cn } from "../lib/utils";
import { formatRelativeTime } from "../lib/time";
import {
  useMarkAllRead,
  useMarkRead,
  useNotifications,
} from "../hooks/useNotifications";
import type { Notification, NotificationType } from "../types/notification";

const TYPE_LABELS: Record<NotificationType, string> = {
  review_needs_reply: "Review needs a reply",
  audit_completed: "Audit completed",
  onboarding_invite_accepted: "Onboarding invite accepted",
  gbp_sync_error: "GBP sync error",
  ai_content_ready_for_approval: "AI content ready for approval",
};

/**
 * Full history of the current user's notifications. Reachable via the
 * bell dropdown's "View all" link.
 */
export default function NotificationsPage() {
  const navigate = useNavigate();
  const notificationsQuery = useNotifications();
  const markRead = useMarkRead();
  const markAllRead = useMarkAllRead();

  const notifications = notificationsQuery.data ?? [];
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const handleSelect = (notification: Notification): void => {
    if (!notification.is_read) {
      markRead.mutate(notification.id);
    }
    if (notification.link_url) {
      navigate(notification.link_url);
    }
  };

  return (
    <PageWrapper className="p-6 max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-white">Notifications</h1>
        <GradientButton
          type="button"
          onClick={() => markAllRead.mutate()}
          disabled={markAllRead.isPending || unreadCount === 0}
        >
          Mark all read
        </GradientButton>
      </div>

      {(notificationsQuery.isError || markRead.isError || markAllRead.isError) && (
        <p className="text-sm text-red-300">
          {extractErrorMessage(
            notificationsQuery.error ?? markRead.error ?? markAllRead.error,
            "Something went wrong loading notifications."
          )}
        </p>
      )}

      <GlassCard>
        {notificationsQuery.isLoading ? (
          <p className="text-white/70">Loading notifications...</p>
        ) : notifications.length === 0 ? (
          <p className="text-white/70">You have no notifications yet.</p>
        ) : (
          <AnimatedList>
            {notifications.map((notification) => (
              <button
                key={notification.id}
                type="button"
                onClick={() => handleSelect(notification)}
                className={cn(
                  "w-full text-left flex flex-col gap-1 py-3 px-3 mb-2 last:mb-0 rounded-xl border-l-4 transition-colors",
                  notification.is_read
                    ? "border-transparent bg-white/5 opacity-70 hover:opacity-100"
                    : "border-brand-400 bg-white/10 hover:bg-white/15"
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="px-2 py-0.5 rounded-full text-xs bg-white/10 text-white/70 border border-white/20">
                    {TYPE_LABELS[notification.type]}
                  </span>
                  <span className="text-xs text-white/40 whitespace-nowrap">
                    {formatRelativeTime(notification.created_at)}
                  </span>
                </div>
                <p
                  className={cn(
                    "text-white",
                    notification.is_read ? "font-normal" : "font-semibold"
                  )}
                >
                  {notification.title}
                </p>
                <p className="text-sm text-white/60">{notification.message}</p>
              </button>
            ))}
          </AnimatedList>
        )}
      </GlassCard>
    </PageWrapper>
  );
}
