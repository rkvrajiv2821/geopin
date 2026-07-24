import { useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { motion } from "framer-motion";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { AnimatedInput } from "../components/ui/AnimatedInput";
import { AnimatedList } from "../components/ui/AnimatedList";
import { useAuth } from "../hooks/useAuth";
import { useAgencyStaff, useInviteStaff, useRemoveStaff } from "../hooks/useAgency";
import { extractErrorMessage } from "../lib/errors";
import type { InvitableRole } from "../services/agencyService";
import type { UserRole } from "../types/roles";

const INVITABLE_ROLES: { value: InvitableRole; label: string }[] = [
  { value: "agency_admin", label: "Agency Admin" },
  { value: "agency_agent", label: "Agency Agent" },
];

const ROLE_LABELS: Record<UserRole, string> = {
  platform_admin: "Platform Admin",
  agency_owner: "Agency Owner",
  agency_admin: "Agency Admin",
  agency_agent: "Agency Agent",
  client_owner: "Client Owner",
};

export default function AgencyStaffPage() {
  const { user } = useAuth();
  const agencyId = user?.agency_id ?? undefined;
  const { data: staff, isLoading } = useAgencyStaff(agencyId);
  const inviteStaff = useInviteStaff(agencyId ?? 0);
  const removeStaff = useRemoveStaff(agencyId ?? 0);

  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<InvitableRole>("agency_agent");
  const [error, setError] = useState("");

  const handleInvite = async (
    event: FormEvent<HTMLFormElement>
  ): Promise<void> => {
    event.preventDefault();
    setError("");

    if (!agencyId) return;
    if (!email || !fullName) {
      setError("Email and full name are required.");
      return;
    }

    try {
      await inviteStaff.mutateAsync({ email, full_name: fullName, role });
      setEmail("");
      setFullName("");
      setRole("agency_agent");
    } catch (err) {
      setError(extractErrorMessage(err, "Could not invite staff member."));
    }
  };

  const handleRemove = async (userId: number): Promise<void> => {
    setError("");
    try {
      await removeStaff.mutateAsync(userId);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not remove staff member."));
    }
  };

  return (
    <PageWrapper className="p-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-semibold mb-6">Agency Staff</h1>

      <GlassCard className="mb-8">
        <h2 className="text-lg font-medium mb-4">Invite Staff Member</h2>
        <form onSubmit={handleInvite} className="space-y-4" noValidate>
          <AnimatedInput
            label="Email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event: ChangeEvent<HTMLInputElement>) =>
              setEmail(event.target.value)
            }
            required
          />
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
          <div>
            <label className="block text-sm font-medium mb-1">Role</label>
            <select
              value={role}
              onChange={(event: ChangeEvent<HTMLSelectElement>) =>
                setRole(event.target.value as InvitableRole)
              }
              className="w-full px-4 py-3 rounded-xl border-2 bg-white/5 border-gray-200/40 outline-none focus:border-brand-500 transition-colors"
            >
              {INVITABLE_ROLES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          {error && <p className="text-red-400 text-sm">{error}</p>}

          <GradientButton
            type="submit"
            disabled={inviteStaff.isPending}
            className="w-full"
          >
            {inviteStaff.isPending ? "Inviting..." : "Invite"}
          </GradientButton>
        </form>
      </GlassCard>

      {isLoading ? (
        <p className="text-white/70">Loading staff...</p>
      ) : staff && staff.length > 0 ? (
        <AnimatedList>
          {staff.map((member) => (
            <GlassCard
              key={member.id}
              className="mb-4 flex items-center justify-between"
            >
              <div>
                <p className="font-medium">{member.full_name}</p>
                <p className="text-sm text-white/60">{member.email}</p>
                <span className="inline-block mt-1 px-2 py-0.5 rounded-full text-xs bg-brand-500/20 text-brand-200">
                  {ROLE_LABELS[member.role]}
                </span>
              </div>
              <motion.button
                type="button"
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => handleRemove(member.id)}
                disabled={removeStaff.isPending}
                className="px-4 py-2 rounded-full text-sm font-medium text-red-300 border border-red-400/40 hover:bg-red-500/10 disabled:opacity-50 transition-colors"
              >
                Remove
              </motion.button>
            </GlassCard>
          ))}
        </AnimatedList>
      ) : (
        <p className="text-white/70">No staff members yet.</p>
      )}
    </PageWrapper>
  );
}
