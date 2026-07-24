import { createContext, useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import * as authService from "../services/authService";
import type { RegisterPayload, TokenResponse } from "../types/auth";
import type { User } from "../types/user";

export interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  loginWithTokens: (tokens: TokenResponse) => Promise<void>;
  logout: () => Promise<void>;
  register: (data: RegisterPayload) => Promise<void>;
  refetchUser: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextType | undefined>(
  undefined
);

function storeTokens(tokens: TokenResponse): void {
  localStorage.setItem("access_token", tokens.access_token);
  localStorage.setItem("refresh_token", tokens.refresh_token);
}

function clearTokens(): void {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refetchUser = useCallback(async (): Promise<void> => {
    const me = await authService.getCurrentUser();
    setUser(me);
  }, []);

  useEffect(() => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      setIsLoading(false);
      return;
    }

    authService
      .getCurrentUser()
      .then(setUser)
      .catch(() => {
        clearTokens();
      })
      .finally(() => setIsLoading(false));
  }, []);

  const login = async (email: string, password: string): Promise<void> => {
    const tokens = await authService.login(email, password);
    storeTokens(tokens);
    await refetchUser();
  };

  // Used by AuthCallbackPage after a Google OAuth redirect hands back
  // tokens in the URL query string (see backend GET /auth/google/callback).
  const loginWithTokens = async (tokens: TokenResponse): Promise<void> => {
    storeTokens(tokens);
    await refetchUser();
  };

  const register = async (data: RegisterPayload): Promise<void> => {
    const tokens = await authService.register(data);
    storeTokens(tokens);
    await refetchUser();
  };

  const logout = async (): Promise<void> => {
    const refreshToken = localStorage.getItem("refresh_token");
    try {
      if (refreshToken) {
        await authService.logout(refreshToken);
      }
    } catch {
      // Best-effort server-side revoke; local session is cleared regardless.
    } finally {
      clearTokens();
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        login,
        loginWithTokens,
        logout,
        register,
        refetchUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
