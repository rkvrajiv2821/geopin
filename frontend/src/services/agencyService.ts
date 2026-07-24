import api from "./api";
import type { Agency, StaffMember } from "../types/agency";
import type { UserRole } from "../types/roles";

/**
 * Typed wrappers around the /agencies/* endpoints. Components should
 * call these (via the useAgency/useClients hooks) rather than hitting
 * `api` directly.
 */

/** Roles selectable when inviting a new staff member. */
export type InvitableRole = Extract<UserRole, "agency_admin" | "agency_agent">;

export interface UpdateAgencyPayload {
  name?: string;
  logo_url?: string;
  website?: string;
  phone?: string;
}

export interface InviteStaffPayload {
  email: string;
  full_name: string;
  role: InvitableRole;
}

export async function getAgency(id: number): Promise<Agency> {
  const { data } = await api.get<Agency>(`/agencies/${id}`);
  return data;
}

export async function updateAgency(
  id: number,
  data: UpdateAgencyPayload
): Promise<Agency> {
  const { data: agency } = await api.put<Agency>(`/agencies/${id}`, data);
  return agency;
}

export async function listStaff(agencyId: number): Promise<StaffMember[]> {
  const { data } = await api.get<StaffMember[]>(`/agencies/${agencyId}/users`);
  return data;
}

export async function inviteStaff(
  agencyId: number,
  data: InviteStaffPayload
): Promise<StaffMember> {
  const { data: staff } = await api.post<StaffMember>(
    `/agencies/${agencyId}/users/invite`,
    data
  );
  return staff;
}

export async function updateStaffRole(
  agencyId: number,
  userId: number,
  role: UserRole
): Promise<StaffMember> {
  const { data } = await api.put<StaffMember>(
    `/agencies/${agencyId}/users/${userId}/role`,
    { role }
  );
  return data;
}

export async function removeStaff(
  agencyId: number,
  userId: number
): Promise<void> {
  await api.delete(`/agencies/${agencyId}/users/${userId}`);
}
