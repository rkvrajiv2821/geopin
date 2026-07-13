import api from "./api";
import type { RegisterPayload, TokenResponse } from "../types/auth";
import type { User } from "../types/user";

/**
 * Typed wrappers around the /auth/* endpoints. Components should call
 * these (via AuthContext) rather than hitting `api` directly.
 */

export async function register(data: RegisterPayload): Promise<TokenResponse> {
  const { data: tokens } = await api.post<TokenResponse>("/auth/register", {
    agency_name: data.agencyName,
    email: data.email,
    password: data.password,
    full_name: data.fullName,
  });
  return tokens;
}

export async function login(
  email: string,
  password: string
): Promise<TokenResponse> {
  // Backend's /auth/login accepts a JSON body (see backend/app/schemas/auth.py::LoginRequest),
  // not OAuth2PasswordRequestForm's form-encoded username/password.
  const { data: tokens } = await api.post<TokenResponse>("/auth/login", {
    email,
    password,
  });
  return tokens;
}

export async function refresh(refreshToken: string): Promise<TokenResponse> {
  const { data: tokens } = await api.post<TokenResponse>("/auth/refresh", {
    refresh_token: refreshToken,
  });
  return tokens;
}

export async function logout(refreshToken: string): Promise<void> {
  await api.post("/auth/logout", { refresh_token: refreshToken });
}

export async function getCurrentUser(): Promise<User> {
  const { data: user } = await api.get<User>("/auth/me");
  return user;
}

interface GoogleLoginUrlResponse {
  authorization_url: string;
}

export async function getGoogleLoginUrl(): Promise<string> {
  const { data } = await api.get<GoogleLoginUrlResponse>("/auth/google/login");
  return data.authorization_url;
}
