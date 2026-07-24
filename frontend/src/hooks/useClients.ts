import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as clientService from "../services/clientService";
import type {
  ClientBusiness,
  ClientBusinessInput,
  ClientBusinessUpdateInput,
} from "../types/client";

/** GET /clients */
export function useClients() {
  return useQuery<ClientBusiness[]>({
    queryKey: ["clients"],
    queryFn: () => clientService.listClients(),
  });
}

/** GET /clients/{id} */
export function useClient(id: number | undefined) {
  return useQuery<ClientBusiness>({
    queryKey: ["clients", id],
    queryFn: () => clientService.getClient(id as number),
    enabled: id !== undefined,
  });
}

/** POST /clients */
export function useCreateClient() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: ClientBusinessInput) => clientService.createClient(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["clients"] });
    },
  });
}

/** PUT /clients/{id} */
export function useUpdateClient() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      data,
    }: {
      id: number;
      data: ClientBusinessUpdateInput;
    }) => clientService.updateClient(id, data),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["clients"] });
      queryClient.invalidateQueries({ queryKey: ["clients", updated.id] });
    },
  });
}

/** DELETE /clients/{id} */
export function useDeleteClient() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => clientService.deleteClient(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["clients"] });
    },
  });
}
