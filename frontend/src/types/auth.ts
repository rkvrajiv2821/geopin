/**
 * Response shape returned by the backend's token-issuing auth endpoints
 * (POST /auth/register, /auth/login, /auth/refresh).
 */
export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

/** Payload accepted by authService.register / AuthContext.register. */
export interface RegisterPayload {
  agencyName: string;
  email: string;
  password: string;
  fullName: string;
}
