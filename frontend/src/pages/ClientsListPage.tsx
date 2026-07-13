import { Link } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { AnimatedList } from "../components/ui/AnimatedList";
import { useClients } from "../hooks/useClients";
import type { ClientBusinessStatus } from "../types/client";

const STATUS_LABELS: Record<ClientBusinessStatus, string> = {
  onboarding: "Onboarding",
  active: "Active",
  paused: "Paused",
  churned: "Churned",
};

const STATUS_STYLES: Record<ClientBusinessStatus, string> = {
  onboarding: "bg-yellow-500/20 text-yellow-200",
  active: "bg-green-500/20 text-green-200",
  paused: "bg-gray-500/20 text-gray-200",
  churned: "bg-red-500/20 text-red-200",
};

export default function ClientsListPage() {
  const { data: clients, isLoading } = useClients();

  return (
    <PageWrapper className="p-6 max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold">Clients</h1>
        <Link to="/clients/new">
          <GradientButton type="button">New Client</GradientButton>
        </Link>
      </div>

      {isLoading ? (
        <p className="text-white/70">Loading clients...</p>
      ) : clients && clients.length > 0 ? (
        <AnimatedList>
          {clients.map((client) => (
            <Link key={client.id} to={`/clients/${client.id}`}>
              <GlassCard className="mb-4 flex items-center justify-between cursor-pointer">
                <div>
                  <p className="font-medium">{client.name}</p>
                  <p className="text-sm text-white/60">
                    {client.industry_hint ?? "—"}
                  </p>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-xs ${STATUS_STYLES[client.status]}`}
                >
                  {STATUS_LABELS[client.status]}
                </span>
              </GlassCard>
            </Link>
          ))}
        </AnimatedList>
      ) : (
        <p className="text-white/70">No clients yet.</p>
      )}
    </PageWrapper>
  );
}
