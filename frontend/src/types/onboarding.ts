/**
 * Mirrors the backend's onboarding invite response shape as returned by
 * POST/GET /onboarding/invites (backend/app/schemas/onboarding.py). Keep in
 * sync with any changes made there.
 */
export interface OnboardingInvite {
  id: number;
  client_business_id: number;
  email: string;
  status: string;
  expires_at: string;
  created_at: string;
  completed_at: string | null;
}

/**
 * Mirrors the public GET /onboarding/invites/{token} response used to
 * validate an invite token before rendering the accept-invite form.
 */
export interface OnboardingInviteValidation {
  valid: boolean;
  client_business_name: string | null;
  email: string | null;
  status: string;
}
