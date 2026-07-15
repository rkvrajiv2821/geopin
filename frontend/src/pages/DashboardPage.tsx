import { Navigate, useNavigate } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { AnimatedList } from "../components/ui/AnimatedList";
import { NotificationBell } from "../components/notifications/NotificationBell";
import { useAuth } from "../hooks/useAuth";
import { useClients } from "../hooks/useClients";
import type { ClientBusiness } from "../types/client";

const STATUS_STYLES: Record<string, string> = {
  active: "bg-emerald-500/20 text-emerald-300 border border-emerald-400/30",
  onboarding: "bg-amber-500/20 text-amber-300 border border-amber-400/30",
  paused: "bg-gray-500/20 text-gray-300 border border-gray-400/30",
  churned: "bg-red-500/20 text-red-300 border border-red-400/30",
};

function StatusBadge({ status }: { status: string }) {
  const style =
    STATUS_STYLES[status.toLowerCase()] ??
    "bg-white/10 text-white/70 border border-white/20";
  return (
    <span
      className={`px-2.5 py-1 rounded-full text-xs font-medium capitalize ${style}`}
    >
      {status}
    </span>
  );
}

/**
 * Agency-side landing page. Client-portal users (client_owner) never see
 * this — they're redirected to /portal. Agency roles get a summary of
 * their client roster plus quick links into the other modules.
 */
export default function DashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const clientsQuery = useClients();

  if (!user) {
    return null;
  }

  if (user.role === "client_owner") {
    return <Navigate to="/portal" replace />;
  }

  const clients: ClientBusiness[] = clientsQuery.data ?? [];
  const canManageAgency =
    user.role === "agency_owner" || user.role === "agency_admin";

  return (
    <PageWrapper className="p-6 max-w-4xl mx-auto space-y-6">
      <GlassCard>
        <div className="flex items-center justify-between mb-2">
          <h1 className="text-2xl font-semibold text-white">Dashboard</h1>
          <NotificationBell />
        </div>

        {clientsQuery.isLoading ? (
          <p className="text-white/70">Loading your clients...</p>
        ) : clientsQuery.isError ? (
          <p className="text-white/70">
            Unable to load client businesses right now.
          </p>
        ) : (
          <p className="text-white/70">
            You manage {clients.length} client business
            {clients.length === 1 ? "" : "es"}.
          </p>
        )}

        {clients.length > 0 && (
          <div className="mt-4">
            <AnimatedList>
              {clients.slice(0, 5).map((client) => (
                <div
                  key={client.id}
                  className="flex items-center justify-between py-3 border-b border-white/10 last:border-b-0"
                >
                  <div>
                    <p className="text-white font-medium">{client.name}</p>
                    {client.industry_hint && (
                      <p className="text-white/50 text-sm">
                        {client.industry_hint}
                      </p>
                    )}
                  </div>
                  <StatusBadge status={client.status} />
                </div>
              ))}
            </AnimatedList>
          </div>
        )}

        <GradientButton onClick={() => navigate("/clients")} className="mt-6">
          View All Clients
        </GradientButton>
      </GlassCard>

      <GlassCard>
        <h2 className="text-lg font-semibold text-white mb-4">Quick Links</h2>
        <div className="flex flex-wrap gap-3">
          <GradientButton onClick={() => navigate("/clients")}>
            Clients
          </GradientButton>

          {canManageAgency && (
            <>
              <GradientButton onClick={() => navigate("/agency/staff")}>
                Staff
              </GradientButton>
              <GradientButton onClick={() => navigate("/agency/settings")}>
                Agency Settings
              </GradientButton>
            </>
          )}
        </div>
      </GlassCard>
    </PageWrapper>
  );
}
