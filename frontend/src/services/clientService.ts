import api from "./api";
import type {
  ClientBusiness,
  ClientBusinessInput,
  ClientBusinessUpdateInput,
} from "../types/client";

/**
 * Typed wrappers around the /clients endpoints. Components should
 * call these (via the useClients hooks) rather than hitting `api`
 * directly.
 */

export async function listClients(): Promise<ClientBusiness[]> {
  const { data } = await api.get<ClientBusiness[]>("/clients");
  return data;
}

export async function createClient(
  data: ClientBusinessInput
): Promise<ClientBusiness> {
  const { data: client } = await api.post<ClientBusiness>("/clients", data);
  return client;
}

export async function getClient(id: number): Promise<ClientBusiness> {
  const { data } = await api.get<ClientBusiness>(`/clients/${id}`);
  return data;
}

export async function updateClient(
  id: number,
  data: ClientBusinessUpdateInput
): Promise<ClientBusiness> {
  const { data: client } = await api.put<ClientBusiness>(
    `/clients/${id}`,
    data
  );
  return client;
}

export async function deleteClient(id: number): Promise<void> {
  await api.delete(`/clients/${id}`);
}
