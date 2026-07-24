/**
 * Mirrors the backend's UserRole enum (backend/app/models). Keep in sync
 * with any changes made there.
 */
export type UserRole =
  | "platform_admin"
  | "agency_owner"
  | "agency_admin"
  | "agency_agent"
  | "client_owner";
