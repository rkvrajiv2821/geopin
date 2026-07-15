import api from "./api";
import type { Notification } from "../types/notification";

/**
 * Typed wrappers around the /notifications endpoints. Components should
 * call these (via the useNotifications hooks) rather than hitting `api`
 * directly.
 */

export async function listNotifications(): Promise<Notification[]> {
  const { data } = await api.get<Notification[]>("/notifications");
  return data;
}

export async function markRead(id: number): Promise<Notification> {
  const { data } = await api.put<Notification>(`/notifications/${id}/read`);
  return data;
}

export async function markAllRead(): Promise<{ marked_read: number }> {
  const { data } = await api.put<{ marked_read: number }>(
    "/notifications/read-all"
  );
  return data;
}
