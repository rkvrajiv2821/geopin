import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as agencyService from "../services/agencyService";
import type {
  InviteStaffPayload,
  UpdateAgencyPayload,
} from "../services/agencyService";
import type { Agency, StaffMember } from "../types/agency";
import type { UserRole } from "../types/roles";

/** GET /agencies/{id} */
export function useAgency(id: number | undefined) {
  return useQuery<Agency>({
    queryKey: ["agency", id],
    queryFn: () => agencyService.getAgency(id as number),
    enabled: id !== undefined,
  });
}

/** PUT /agencies/{id} */
export function useUpdateAgency() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: UpdateAgencyPayload }) =>
      agencyService.updateAgency(id, data),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["agency", updated.id] });
    },
  });
}

/** GET /agencies/{id}/users */
export function useAgencyStaff(agencyId: number | undefined) {
  return useQuery<StaffMember[]>({
    queryKey: ["agency", agencyId, "staff"],
    queryFn: () => agencyService.listStaff(agencyId as number),
    enabled: agencyId !== undefined,
  });
}

/** POST /agencies/{id}/users/invite */
export function useInviteStaff(agencyId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: InviteStaffPayload) =>
      agencyService.inviteStaff(agencyId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agency", agencyId, "staff"] });
    },
  });
}

/** PUT /agencies/{id}/users/{user_id}/role */
export function useUpdateStaffRole(agencyId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, role }: { userId: number; role: UserRole }) =>
      agencyService.updateStaffRole(agencyId, userId, role),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agency", agencyId, "staff"] });
    },
  });
}

/** DELETE /agencies/{id}/users/{user_id} */
export function useRemoveStaff(agencyId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: number) => agencyService.removeStaff(agencyId, userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agency", agencyId, "staff"] });
    },
  });
}
