import { useNavigate } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { ClientForm } from "../components/forms/ClientForm";
import { useCreateClient } from "../hooks/useClients";
import type { ClientBusinessInput } from "../types/client";

export default function ClientNewPage() {
  const navigate = useNavigate();
  const createClient = useCreateClient();

  const handleSubmit = async (data: ClientBusinessInput): Promise<void> => {
    const client = await createClient.mutateAsync(data);
    navigate(`/clients/${client.id}`);
  };

  return (
    <PageWrapper className="p-6 max-w-2xl mx-auto">
      <GlassCard>
        <h1 className="text-2xl font-semibold mb-6">New Client</h1>
        <ClientForm onSubmit={handleSubmit} submitLabel="Create Client" />
      </GlassCard>
    </PageWrapper>
  );
}
