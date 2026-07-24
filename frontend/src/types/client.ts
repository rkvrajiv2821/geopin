export type ClientBusinessStatus =
  | "onboarding"
  | "active"
  | "paused"
  | "churned";

/**
 * Mirrors the backend's ClientBusiness model as returned by the
 * /clients endpoints.
 */
export interface ClientBusiness {
  id: number;
  agency_id: number;
  name: string;
  industry_hint: string | null;
  website_url: string | null;
  phone: string | null;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  state: string | null;
  postal_code: string | null;
  country: string | null;
  status: ClientBusinessStatus;
  reply_tone: string | null;
  created_at: string;
}

/** Payload accepted by POST /clients. */
export interface ClientBusinessInput {
  name: string;
  industry_hint?: string;
  website_url?: string;
  phone?: string;
  address_line1?: string;
  address_line2?: string;
  city?: string;
  state?: string;
  postal_code?: string;
  country?: string;
}

/** Payload accepted by PUT /clients/{id} (partial update). */
export type ClientBusinessUpdateInput = Partial<ClientBusinessInput>;
