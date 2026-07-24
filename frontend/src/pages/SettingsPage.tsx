import { useNavigate } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { useAuth } from "../hooks/useAuth";

/**
 * Low-priority placeholder settings hub. Links out to the real settings
 * surfaces owned by other modules (profile, agency settings) rather than
 * duplicating their content here.
 */
export default function SettingsPage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  if (!user) {
    return null;
  }

  const isAgencyRole = user.role !== "client_owner";

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <GlassCard className="w-full max-w-md">
        <h1 className="text-2xl font-semibold text-white mb-6">Settings</h1>

        <div className="space-y-4">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-white font-medium">Account</p>
              <p className="text-white/50 text-sm">
                Manage your profile details
              </p>
            </div>
            <GradientButton onClick={() => navigate("/profile")}>
              Open
            </GradientButton>
          </div>

          {isAgencyRole && (
            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-white font-medium">Agency Settings</p>
                <p className="text-white/50 text-sm">
                  Manage agency-wide configuration
                </p>
              </div>
              <GradientButton onClick={() => navigate("/agency/settings")}>
                Open
              </GradientButton>
            </div>
          )}
        </div>
      </GlassCard>
    </PageWrapper>
  );
}
