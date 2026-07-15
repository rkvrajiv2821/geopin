import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { UseQueryResult } from "@tanstack/react-query";
import * as notificationService from "../services/notificationService";
import type { Notification } from "../types/notification";

/** How often the bell/list poll for new notifications, in milliseconds. */
const REFETCH_INTERVAL_MS = 60000;

/** GET /notifications */
export function useNotifications(): UseQueryResult<Notification[]> {
  return useQuery<Notification[]>({
    queryKey: ["notifications"],
    queryFn: () => notificationService.listNotifications(),
    refetchInterval: REFETCH_INTERVAL_MS,
  });
}

/** PUT /notifications/{id}/read */
export function useMarkRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => notificationService.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}

/** PUT /notifications/read-all */
export function useMarkAllRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => notificationService.markAllRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}

/** Derived count of unread notifications, polled via useNotifications. */
export function useUnreadCount(): number {
  const { data } = useNotifications();
  return data?.filter((n) => !n.is_read).length ?? 0;
}
