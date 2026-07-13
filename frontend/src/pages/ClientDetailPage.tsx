import { Link, useNavigate, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { useAuth } from "../hooks/useAuth";
import { useClient, useDeleteClient } from "../hooks/useClients";

const EDITABLE_ROLES = new Set(["agency_owner", "agency_admin"]);

export default function ClientDetailPage() {
  const { id } = useParams<{ id: string }>();
  const clientId = id ? Number(id) : undefined;
  const { user } = useAuth();
  const navigate = useNavigate();
  const { data: client, isLoading } = useClient(clientId);
  const deleteClient = useDeleteClient();

  const canDelete = user ? EDITABLE_ROLES.has(user.role) : false;

  const handleDelete = async (): Promise<void> => {
    if (!clientId) return;
    if (!window.confirm("Delete this client? This cannot be undone.")) return;
    await deleteClient.mutateAsync(clientId);
    navigate("/clients");
  };

  if (isLoading || !client) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <p className="text-white/70">Loading...</p>
      </PageWrapper>
    );
  }

  const fields: { label: string; value: string }[] = [
    { label: "Industry", value: client.industry_hint ?? "—" },
    { label: "Website", value: client.website_url ?? "—" },
    { label: "Phone", value: client.phone ?? "—" },
    { label: "Address Line 1", value: client.address_line1 ?? "—" },
    { label: "Address Line 2", value: client.address_line2 ?? "—" },
    { label: "City", value: client.city ?? "—" },
    { label: "State", value: client.state ?? "—" },
    { label: "Postal Code", value: client.postal_code ?? "—" },
    { label: "Country", value: client.country ?? "—" },
    { label: "Status", value: client.status },
    { label: "Reply Tone", value: client.reply_tone ?? "—" },
  ];

  return (
    <PageWrapper className="p-6 max-w-2xl mx-auto">
      <GlassCard>
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-semibold">{client.name}</h1>
          <Link
            to={`/clients/${client.id}/edit`}
            className="text-brand-300 hover:text-brand-200 font-medium"
          >
            Edit
          </Link>
        </div>

        <dl className="space-y-3">
          {fields.map((field) => (
            <div key={field.label}>
              <dt className="text-sm text-gray-500">{field.label}</dt>
              <dd className="text-lg">{field.value}</dd>
            </div>
          ))}
        </dl>

        {canDelete && (
          <motion.button
            type="button"
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleDelete}
            disabled={deleteClient.isPending}
            className="mt-8 px-6 py-3 rounded-full text-sm font-medium text-red-300 border border-red-400/40 hover:bg-red-500/10 disabled:opacity-50 transition-colors"
          >
            {deleteClient.isPending ? "Deleting..." : "Delete Client"}
          </motion.button>
        )}
      </GlassCard>
    </PageWrapper>
  );
}
