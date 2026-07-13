import { useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatedInput } from "../ui/AnimatedInput";
import { GradientButton } from "../ui/GradientButton";
import { useAuth } from "../../hooks/useAuth";
import { extractErrorMessage } from "../../lib/errors";

export function RegisterForm() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [agencyName, setAgencyName] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    setError("");

    if (!agencyName || !fullName || !email || !password) {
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
      await register({ agencyName, email, password, fullName });
      navigate("/dashboard");
    } catch (err) {
      setError(extractErrorMessage(err, "Could not create your account."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <AnimatedInput
        label="Agency Name"
        type="text"
        autoComplete="organization"
        value={agencyName}
        onChange={(event: ChangeEvent<HTMLInputElement>) => setAgencyName(event.target.value)}
        required
      />
      <AnimatedInput
        label="Full Name"
        type="text"
        autoComplete="name"
        value={fullName}
        onChange={(event: ChangeEvent<HTMLInputElement>) => setFullName(event.target.value)}
        required
      />
      <AnimatedInput
        label="Email"
        type="email"
        autoComplete="email"
        value={email}
        onChange={(event: ChangeEvent<HTMLInputElement>) => setEmail(event.target.value)}
        required
      />
      <AnimatedInput
        label="Password"
        type="password"
        autoComplete="new-password"
        value={password}
        onChange={(event: ChangeEvent<HTMLInputElement>) => setPassword(event.target.value)}
        required
      />
      <AnimatedInput
        label="Confirm Password"
        type="password"
        autoComplete="new-password"
        value={confirmPassword}
        onChange={(event: ChangeEvent<HTMLInputElement>) => setConfirmPassword(event.target.value)}
        required
      />
      {error && <p className="text-red-400 text-sm">{error}</p>}
      <GradientButton type="submit" disabled={isSubmitting} className="w-full">
        {isSubmitting ? "Creating account..." : "Create Account"}
      </GradientButton>
    </form>
  );
}
