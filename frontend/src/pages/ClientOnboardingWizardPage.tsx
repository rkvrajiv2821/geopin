import { useEffect, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { AnimatedInput } from "../components/ui/AnimatedInput";
import { AnimatedList } from "../components/ui/AnimatedList";
import { GradientButton } from "../components/ui/GradientButton";
import { InviteForm } from "../components/onboarding/InviteForm";
import { useClient } from "../hooks/useClients";
import { useInvites } from "../hooks/useOnboarding";
import { extractErrorMessage } from "../lib/errors";
import * as onboardingService from "../services/onboardingService";

/**
 * Agency-facing onboarding wizard for a single client business
 * (/clients/:id/onboarding). Intentionally lightweight — records a few
 * hint fields for the future AI-assisted onboarding module, and lets the
 * agency invite the client's contact to the client portal.
 */
export default function ClientOnboardingWizardPage() {
  const { id } = useParams<{ id: string }>();
  const clientId = id ? Number(id) : undefined;
  const navigate = useNavigate();

  const { data: client, isLoading: isLoadingClient } = useClient(clientId);
  const { data: invites, isLoading: isLoadingInvites } = useInvites(clientId);

  const [businessName, setBusinessName] = useState("");
  const [categoryHint, setCategoryHint] = useState("");
  const [descriptionHint, setDescriptionHint] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (client) {
      setBusinessName((current) => current || client.name);
      setCategoryHint((current) => current || client.industry_hint || "");
    }
  }, [client]);

  const startOnboarding = useMutation({
    mutationFn: () =>
      onboardingService.startOnboarding(clientId as number, {
        business_name: businessName,
        category_hint: categoryHint,
        description_hint: descriptionHint,
      }),
  });

  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>
  ): Promise<void> => {
    event.preventDefault();
    setError("");
    setSuccess(false);

    if (!businessName) {
      setError("Business name is required.");
      return;
    }

    try {
      await startOnboarding.mutateAsync();
      setSuccess(true);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not save onboarding details."));
    }
  };

  if (!clientId) {
    return null;
  }

  return (
    <PageWrapper className="max-w-3xl mx-auto p-6 space-y-6">
      <button
        type="button"
        onClick={() => navigate(-1)}
        className="text-white/60 hover:text-white text-sm"
      >
        &larr; Back
      </button>

      <GlassCard>
        <h1 className="text-2xl font-semibold text-white mb-1">
          Client onboarding
        </h1>
        <p className="text-white/60 text-sm mb-6">
          {isLoadingClient
            ? "Loading client..."
            : client
            ? `Set up onboarding details for ${client.name}.`
            : "Set up onboarding details for this client."}
        </p>

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <AnimatedInput
            label="Business name"
            type="text"
            value={businessName}
            onChange={(event: ChangeEvent<HTMLInputElement>) =>
              setBusinessName(event.target.value)
            }
            required
          />
          <AnimatedInput
            label="Category hint"
            type="text"
            placeholder="e.g. Plumber, Dentist, Coffee Shop"
            value={categoryHint}
            onChange={(event: ChangeEvent<HTMLInputElement>) =>
              setCategoryHint(event.target.value)
            }
          />
          <AnimatedInput
            label="Description hint"
            type="text"
            placeholder="A short note about the business"
            value={descriptionHint}
            onChange={(event: ChangeEvent<HTMLInputElement>) =>
              setDescriptionHint(event.target.value)
            }
          />
          {error && <p className="text-red-400 text-sm">{error}</p>}
          {success && (
            <p className="text-green-400 text-sm">
              Onboarding details saved.
            </p>
          )}
          <GradientButton
            type="submit"
            disabled={startOnboarding.isPending}
            className="w-full"
          >
            {startOnboarding.isPending ? "Saving..." : "Save onboarding details"}
          </GradientButton>
        </form>
      </GlassCard>

      <GlassCard>
        <h2 className="text-xl font-semibold text-white mb-1">
          Invite the client
        </h2>
        <p className="text-white/60 text-sm mb-6">
          Send an email invite so the client can set up their portal account.
        </p>
        <InviteForm clientId={clientId} />

        <div className="mt-8">
          <h3 className="text-sm font-medium text-white/70 mb-3">
            Sent invites
          </h3>
          {isLoadingInvites ? (
            <p className="text-white/50 text-sm">Loading invites...</p>
          ) : invites && invites.length > 0 ? (
            <AnimatedList>
              {invites.map((invite) => (
                <div
                  key={invite.id}
                  className="flex items-center justify-between py-2 border-b border-white/10 last:border-b-0"
                >
                  <span className="text-white/80 text-sm">{invite.email}</span>
                  <span className="text-white/50 text-xs uppercase tracking-wide">
                    {invite.status}
                  </span>
                </div>
              ))}
            </AnimatedList>
          ) : (
            <p className="text-white/50 text-sm">No invites sent yet.</p>
          )}
        </div>
      </GlassCard>
    </PageWrapper>
  );
}
