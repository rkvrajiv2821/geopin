import api from "./api";
import type { TokenResponse } from "../types/auth";
import type { ClientBusiness } from "../types/client";
import type {
  OnboardingInvite,
  OnboardingInviteValidation,
} from "../types/onboarding";

/**
 * Typed wrappers around the /onboarding/* endpoints. Components should
 * call these (via the hooks in hooks/useOnboarding.ts, where available)
 * rather than hitting `api` directly.
 */

export async function createInvite(
  clientBusinessId: number,
  email: string
): Promise<OnboardingInvite> {
  const { data } = await api.post<OnboardingInvite>("/onboarding/invites", {
    client_business_id: clientBusinessId,
    email,
  });
  return data;
}

export async function listInvites(
  clientId: number
): Promise<OnboardingInvite[]> {
  const { data } = await api.get<OnboardingInvite[]>("/onboarding/invites", {
    params: { client_id: clientId },
  });
  return data;
}

/**
 * Public endpoint (no auth required) — validates an invite token before
 * the accept-invite form is shown. Still routed through the shared `api`
 * axios instance; the request interceptor simply won't find a stored
 * token to attach, which is fine since the backend doesn't require one.
 */
export async function validateInviteToken(
  token: string
): Promise<OnboardingInviteValidation> {
  const { data } = await api.get<OnboardingInviteValidation>(
    `/onboarding/invites/${token}`
  );
  return data;
}

export interface AcceptInvitePayload {
  password: string;
  fullName: string;
}

/** Public endpoint (no auth required) — completes the invite and returns a token pair. */
export async function acceptInvite(
  token: string,
  payload: AcceptInvitePayload
): Promise<TokenResponse> {
  const { data } = await api.post<TokenResponse>(
    `/onboarding/invites/${token}/accept`,
    {
      password: payload.password,
      full_name: payload.fullName,
    }
  );
  return data;
}

/** Lightweight hint fields collected on the agency-side onboarding wizard. */
export interface StartOnboardingPayload {
  business_name?: string;
  category_hint?: string;
  description_hint?: string;
}

/** Agency-only — kicks off/records onboarding hints for a client business. */
export async function startOnboarding(
  clientId: number,
  payload: StartOnboardingPayload
): Promise<ClientBusiness> {
  const { data } = await api.post<ClientBusiness>(
    `/onboarding/${clientId}/start`,
    payload
  );
  return data;
}
