import { useState } from "react";
import type { ReactNode } from "react";
import { GradientButton } from "../ui/GradientButton";
import { getGbpConnectUrl } from "../../services/gbpService";
import { extractErrorMessage } from "../../lib/errors";

interface GbpConnectButtonProps {
  /** The client business to connect a Google Business Profile to. */
  clientBusinessId: number | string;
  className?: string;
  children?: ReactNode;
}

/**
 * Kicks off the GBP OAuth flow: fetches the Google authorization URL from
 * the backend, then does a full-page redirect to it (this intentionally
 * leaves the SPA — Google redirects the browser back to the backend's
 * /gbp/oauth/callback, which then redirects to
 * {FRONTEND_URL}/clients/{clientId}/gbp?connected=true).
 */
export function GbpConnectButton({
  clientBusinessId,
  className,
  children,
}: GbpConnectButtonProps) {
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleClick = async (): Promise<void> => {
    setError("");
    setIsLoading(true);
    try {
      const url = await getGbpConnectUrl(clientBusinessId);
      window.location.href = url;
    } catch (err) {
      setError(
        extractErrorMessage(
          err,
          "Unable to start the Google Business Profile connection."
        )
      );
      setIsLoading(false);
    }
  };

  return (
    <div>
      <GradientButton
        type="button"
        onClick={handleClick}
        disabled={isLoading}
        className={className}
      >
        {isLoading ? "Redirecting…" : children ?? "Connect Google Business Profile"}
      </GradientButton>
      {error && <p className="text-red-400 text-sm mt-2">{error}</p>}
    </div>
  );
}
