import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { cn } from "../../lib/utils";
import { extractErrorMessage } from "../../lib/errors";
import { formatRelativeTime } from "../../lib/time";
import {
  useMarkAllRead,
  useMarkRead,
  useNotifications,
} from "../../hooks/useNotifications";
import type { Notification } from "../../types/notification";

const MAX_VISIBLE = 5;
const MESSAGE_TRUNCATE_LENGTH = 80;

function truncate(text: string, max: number): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

/**
 * Bell icon with an unread-count badge that toggles a dropdown of the
 * most recent notifications. Self-contained (no shared header exists to
 * mount it in yet — see NotificationsPage/DashboardPage for the current
 * mount point).
 */
export function NotificationBell() {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  const notificationsQuery = useNotifications();
  const markRead = useMarkRead();
  const markAllRead = useMarkAllRead();

  useEffect(() => {
    function handleClickOutside(event: MouseEvent): void {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () =>
      document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const notifications = notificationsQuery.data ?? [];
  const unreadCount = notifications.filter((n) => !n.is_read).length;
  const recent = [...notifications]
    .sort((a, b) => (a.created_at < b.created_at ? 1 : -1))
    .slice(0, MAX_VISIBLE);

  const handleSelect = (notification: Notification): void => {
    if (!notification.is_read) {
      markRead.mutate(notification.id);
    }
    setIsOpen(false);
    if (notification.link_url) {
      navigate(notification.link_url);
    }
  };

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        aria-label="Notifications"
        onClick={() => setIsOpen((prev) => !prev)}
        className="relative p-2 rounded-full text-white/80 hover:text-white hover:bg-white/10 transition-colors"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="w-6 h-6"
        >
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[1.1rem] h-[1.1rem] px-1 rounded-full bg-red-500 text-white text-[0.65rem] leading-[1.1rem] font-semibold text-center">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {isOpen && (
        <div className="absolute right-0 mt-2 w-80 max-w-[90vw] p-3 rounded-2xl bg-white/10 backdrop-blur-lg border border-white/20 shadow-xl z-50">
          <div className="flex items-center justify-between mb-2 px-1">
            <p className="text-sm font-semibold text-white">Notifications</p>
            <button
              type="button"
              onClick={() => markAllRead.mutate()}
              disabled={markAllRead.isPending || unreadCount === 0}
              className="text-xs text-brand-300 hover:text-brand-200 disabled:opacity-40 disabled:pointer-events-none"
            >
              Mark all read
            </button>
          </div>

          {markAllRead.isError && (
            <p className="text-xs text-red-300 px-1 mb-2">
              {extractErrorMessage(
                markAllRead.error,
                "Failed to mark all as read."
              )}
            </p>
          )}

          {notificationsQuery.isLoading ? (
            <p className="text-sm text-white/60 px-1 py-2">Loading...</p>
          ) : notificationsQuery.isError ? (
            <p className="text-sm text-white/60 px-1 py-2">
              {extractErrorMessage(
                notificationsQuery.error,
                "Unable to load notifications."
              )}
            </p>
          ) : recent.length === 0 ? (
            <p className="text-sm text-white/60 px-1 py-2">
              You&apos;re all caught up.
            </p>
          ) : (
            <ul className="max-h-80 overflow-y-auto divide-y divide-white/10">
              {recent.map((notification) => (
                <li key={notification.id}>
                  <button
                    type="button"
                    onClick={() => handleSelect(notification)}
                    className={cn(
                      "w-full text-left py-2 px-1 rounded-lg hover:bg-white/10 transition-colors",
                      !notification.is_read && "bg-white/5"
                    )}
                  >
                    <p
                      className={cn(
                        "text-sm text-white truncate",
                        !notification.is_read && "font-semibold"
                      )}
                    >
                      {notification.title}
                    </p>
                    <p className="text-xs text-white/60 truncate">
                      {truncate(notification.message, MESSAGE_TRUNCATE_LENGTH)}
                    </p>
                    <p className="text-[0.65rem] text-white/40 mt-0.5">
                      {formatRelativeTime(notification.created_at)}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}

          <button
            type="button"
            onClick={() => {
              setIsOpen(false);
              navigate("/notifications");
            }}
            className="mt-2 w-full text-center text-xs text-brand-300 hover:text-brand-200 py-1"
          >
            View all
          </button>
        </div>
      )}
    </div>
  );
}
