import { useNavigate, useParams } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { ClientForm } from "../components/forms/ClientForm";
import { useClient, useUpdateClient } from "../hooks/useClients";
import type { ClientBusinessInput } from "../types/client";

export default function ClientEditPage() {
  const { id } = useParams<{ id: string }>();
  const clientId = id ? Number(id) : undefined;
  const navigate = useNavigate();
  const { data: client, isLoading } = useClient(clientId);
  const updateClient = useUpdateClient();

  const handleSubmit = async (data: ClientBusinessInput): Promise<void> => {
    if (!clientId) return;
    await updateClient.mutateAsync({ id: clientId, data });
    navigate(`/clients/${clientId}`);
  };

  if (isLoading || !client) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <p className="text-white/70">Loading...</p>
      </PageWrapper>
    );
  }

  return (
    <PageWrapper className="p-6 max-w-2xl mx-auto">
      <GlassCard>
        <h1 className="text-2xl font-semibold mb-6">Edit {client.name}</h1>
        <ClientForm
          initialValues={{
            name: client.name,
            industry_hint: client.industry_hint ?? "",
            website_url: client.website_url ?? "",
            phone: client.phone ?? "",
            address_line1: client.address_line1 ?? "",
            address_line2: client.address_line2 ?? "",
            city: client.city ?? "",
            state: client.state ?? "",
            postal_code: client.postal_code ?? "",
            country: client.country ?? "",
          }}
          onSubmit={handleSubmit}
          submitLabel="Save Changes"
        />
      </GlassCard>
    </PageWrapper>
  );
}
