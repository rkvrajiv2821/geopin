import { useNavigate } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { useAuth } from "../hooks/useAuth";
import type { UserRole } from "../types/roles";

const ROLE_LABELS: Record<UserRole, string> = {
  platform_admin: "Platform Admin",
  agency_owner: "Agency Owner",
  agency_admin: "Agency Admin",
  agency_agent: "Agency Agent",
  client_owner: "Client Owner",
};

export default function ProfilePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async (): Promise<void> => {
    await logout();
    navigate("/login");
  };

  if (!user) {
    return null;
  }

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <GlassCard className="w-full max-w-md">
        <h1 className="text-2xl font-semibold mb-6">My Profile</h1>

        <dl className="space-y-4">
          <div>
            <dt className="text-sm text-gray-500">Full Name</dt>
            <dd className="text-lg">{user.full_name ?? "—"}</dd>
          </div>
          <div>
            <dt className="text-sm text-gray-500">Email</dt>
            <dd className="text-lg">{user.email}</dd>
          </div>
          <div>
            <dt className="text-sm text-gray-500">Role</dt>
            <dd className="text-lg">{ROLE_LABELS[user.role]}</dd>
          </div>
        </dl>

        <GradientButton onClick={handleLogout} className="w-full mt-8">
          Log Out
        </GradientButton>
      </GlassCard>
    </PageWrapper>
  );
}
