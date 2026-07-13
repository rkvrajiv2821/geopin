import { useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { PageWrapper } from "../components/layout/PageWrapper";
import { MeshBackground } from "../components/layout/MeshBackground";
import { GlassCard } from "../components/ui/GlassCard";
import { AnimatedInput } from "../components/ui/AnimatedInput";
import { GradientButton } from "../components/ui/GradientButton";
import { useAuth } from "../hooks/useAuth";
import { extractErrorMessage } from "../lib/errors";
import * as onboardingService from "../services/onboardingService";
import type { OnboardingInviteValidation } from "../types/onboarding";

/**
 * Public landing page for an onboarding invite link
 * (FRONTEND_URL/onboarding/invite/{token}). Validates the token, then lets
 * the invited client contact set a password and create their account.
 */
export default function OnboardingInviteAcceptPage() {
  const { token } = useParams<{ token: string }>();
  const { loginWithTokens } = useAuth();
  const navigate = useNavigate();

  const {
    data: validation,
    isLoading: isValidating,
    isError: isValidationError,
  } = useQuery<OnboardingInviteValidation>({
    queryKey: ["onboarding-invite-validation", token],
    queryFn: () => onboardingService.validateInviteToken(token as string),
    enabled: !!token,
    retry: false,
  });

  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>
  ): Promise<void> => {
    event.preventDefault();
    setError("");

    if (!fullName || !password) {
      setError("All fields are required.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setIsSubmitting(true);
    try {
      const tokens = await onboardingService.acceptInvite(token as string, {
        password,
        fullName,
      });
      await loginWithTokens(tokens);
      navigate("/portal", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Could not complete your account setup."));
    } finally {
      setIsSubmitting(false);
    }
  };

  const isInvalid = !token || isValidationError || (validation && !validation.valid);

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <MeshBackground />
      <GlassCard className="w-full max-w-md">
        {isValidating ? (
          <p className="text-white/70 text-center">Checking your invite...</p>
        ) : isInvalid ? (
          <div className="text-center">
            <h1 className="text-2xl font-semibold text-white mb-2">
              Invite unavailable
            </h1>
            <p className="text-white/60 text-sm">
              {validation && !validation.valid
                ? `This invite is ${validation.status || "no longer valid"}. Please ask your agency to send a new one.`
                : "This invite link is invalid or has expired."}
            </p>
          </div>
        ) : (
          <>
            <h1 className="text-2xl font-semibold text-white mb-1 text-center">
              Set up your account
            </h1>
            <p className="text-white/60 text-sm mb-6 text-center">
              {validation?.client_business_name
                ? `Finish creating your account for ${validation.client_business_name}`
                : "Finish creating your account"}
              {validation?.email ? ` (${validation.email})` : ""}
            </p>

            <form onSubmit={handleSubmit} className="space-y-4" noValidate>
              <AnimatedInput
                label="Full Name"
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(event: ChangeEvent<HTMLInputElement>) =>
                  setFullName(event.target.value)
                }
                required
              />
              <AnimatedInput
                label="Password"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(event: ChangeEvent<HTMLInputElement>) =>
                  setPassword(event.target.value)
                }
                required
              />
              <AnimatedInput
                label="Confirm Password"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(event: ChangeEvent<HTMLInputElement>) =>
                  setConfirmPassword(event.target.value)
                }
                required
              />
              {error && <p className="text-red-400 text-sm">{error}</p>}
              <GradientButton
                type="submit"
                disabled={isSubmitting}
                className="w-full"
              >
                {isSubmitting ? "Creating account..." : "Create Account"}
              </GradientButton>
            </form>
          </>
        )}
      </GlassCard>
    </PageWrapper>
  );
}
