import { useState } from "react";
import { motion } from "framer-motion";
import { getGoogleLoginUrl } from "../../services/authService";
import { extractErrorMessage } from "../../lib/errors";

/**
 * Kicks off the Google OAuth flow: fetches the authorization URL from
 * the backend, then does a full-page redirect to it.
 */
export function GoogleLoginButton() {
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleClick = async (): Promise<void> => {
    setError("");
    setIsLoading(true);
    try {
      const url = await getGoogleLoginUrl();
      window.location.href = url;
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to reach Google sign-in."));
      setIsLoading(false);
    }
  };

  return (
    <div>
      <motion.button
        type="button"
        whileHover={{ scale: 1.02, y: -2 }}
        whileTap={{ scale: 0.98 }}
        onClick={handleClick}
        disabled={isLoading}
        className="w-full px-6 py-3 rounded-full font-semibold text-surface-950 bg-white hover:shadow-lg disabled:opacity-50 disabled:pointer-events-none transition-shadow"
      >
        {isLoading ? "Redirecting..." : "Continue with Google"}
      </motion.button>
      {error && <p className="text-red-400 text-sm mt-2 text-center">{error}</p>}
    </div>
  );
}
