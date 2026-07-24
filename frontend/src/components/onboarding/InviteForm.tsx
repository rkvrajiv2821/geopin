import { useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { AnimatedInput } from "../ui/AnimatedInput";
import { GradientButton } from "../ui/GradientButton";
import { useCreateInvite } from "../../hooks/useOnboarding";
import { extractErrorMessage } from "../../lib/errors";

interface InviteFormProps {
  clientId: number;
}

/**
 * Sends an onboarding invite email to a client contact. Used inside
 * ClientOnboardingWizardPage.
 */
export function InviteForm({ clientId }: InviteFormProps) {
  const createInvite = useCreateInvite(clientId);
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>
  ): Promise<void> => {
    event.preventDefault();
    setError("");
    setSuccess(false);

    if (!email) {
      setError("Email is required.");
      return;
    }

    try {
      await createInvite.mutateAsync(email);
      setEmail("");
      setSuccess(true);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not send the invite."));
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <AnimatedInput
        label="Client contact email"
        type="email"
        autoComplete="email"
        placeholder="owner@client-business.com"
        value={email}
        onChange={(event: ChangeEvent<HTMLInputElement>) =>
          setEmail(event.target.value)
        }
        required
      />
      {error && <p className="text-red-400 text-sm">{error}</p>}
      {success && (
        <p className="text-green-400 text-sm">Invite sent successfully.</p>
      )}
      <GradientButton
        type="submit"
        disabled={createInvite.isPending}
        className="w-full"
      >
        {createInvite.isPending ? "Sending invite..." : "Send Invite"}
      </GradientButton>
    </form>
  );
}
