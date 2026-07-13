import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { PageWrapper } from "../components/layout/PageWrapper";
import { MeshBackground } from "../components/layout/MeshBackground";
import { GlassCard } from "../components/ui/GlassCard";

/**
 * Landing target for GET /auth/google/callback's redirect
 * ({FRONTEND_URL}/auth/callback?access_token=...&refresh_token=...).
 * Persists the tokens, hydrates the user, then strips them from the URL
 * so they don't linger in browser history.
 */
export default function AuthCallbackPage() {
  const [searchParams] = useSearchParams();
  const { loginWithTokens } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const ranRef = useRef(false);

  useEffect(() => {
    if (ranRef.current) return;
    ranRef.current = true;

    const accessToken = searchParams.get("access_token");
    const refreshToken = searchParams.get("refresh_token");

    if (!accessToken || !refreshToken) {
      setError("Missing tokens in Google sign-in redirect.");
      return;
    }

    loginWithTokens({
      access_token: accessToken,
      refresh_token: refreshToken,
      token_type: "bearer",
    })
      .then(() => {
        window.history.replaceState({}, "", "/auth/callback");
        navigate("/dashboard", { replace: true });
      })
      .catch(() => {
        setError("Google sign-in failed. Please try again.");
      });
  }, [searchParams, loginWithTokens, navigate]);

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <MeshBackground />
      <GlassCard className="max-w-md text-center">
        {error ? (
          <>
            <p className="text-red-300 mb-4">{error}</p>
            <a href="/login" className="text-white/80 underline">
              Back to login
            </a>
          </>
        ) : (
          <p className="text-white/70">Signing you in...</p>
        )}
      </GlassCard>
    </PageWrapper>
  );
}
