import type { UserRole } from "./roles";

/**
 * Mirrors the backend's Agency model as returned by
 * GET /agencies/{id} and PUT /agencies/{id}.
 */
export interface Agency {
  id: number;
  name: string;
  slug: string;
  plan: string;
  logo_url: string | null;
  website: string | null;
  phone: string | null;
  is_active: boolean;
}

/**
 * Mirrors a single entry from GET /agencies/{id}/users and the shape
 * returned by the invite/role-update endpoints.
 */
export interface StaffMember {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
}
