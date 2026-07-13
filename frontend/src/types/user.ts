import type { UserRole } from "./roles";

/**
 * Mirrors the backend's User model (backend/app/models/user.py) as
 * returned by GET /auth/me.
 */
export interface User {
  id: number;
  email: string;
  full_name: string | null;
  role: UserRole;
  agency_id: number | null;
  client_business_id: number | null;
  is_active: boolean;
  is_verified: boolean;
}
