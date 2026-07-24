import { useEffect, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { PageWrapper } from "../components/layout/PageWrapper";
import { GlassCard } from "../components/ui/GlassCard";
import { GradientButton } from "../components/ui/GradientButton";
import { AnimatedInput } from "../components/ui/AnimatedInput";
import { useAuth } from "../hooks/useAuth";
import { useAgency, useUpdateAgency } from "../hooks/useAgency";
import { extractErrorMessage } from "../lib/errors";
import type { UpdateAgencyPayload } from "../services/agencyService";

const EDITABLE_ROLES = new Set(["agency_owner", "agency_admin"]);

const EMPTY_FORM: UpdateAgencyPayload = {
  name: "",
  logo_url: "",
  website: "",
  phone: "",
};

export default function AgencySettingsPage() {
  const { user } = useAuth();
  const agencyId = user?.agency_id ?? undefined;
  const { data: agency, isLoading } = useAgency(agencyId);
  const updateAgency = useUpdateAgency();

  const canEdit = user ? EDITABLE_ROLES.has(user.role) : false;

  const [form, setForm] = useState<UpdateAgencyPayload>(EMPTY_FORM);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (agency) {
      setForm({
        name: agency.name,
        logo_url: agency.logo_url ?? "",
        website: agency.website ?? "",
        phone: agency.phone ?? "",
      });
    }
  }, [agency]);

  const handleChange =
    (field: keyof UpdateAgencyPayload) =>
    (event: ChangeEvent<HTMLInputElement>) => {
      setForm((prev) => ({ ...prev, [field]: event.target.value }));
    };

  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>
  ): Promise<void> => {
    event.preventDefault();
    if (!agencyId) return;

    setError("");
    setSuccess(false);
    try {
      await updateAgency.mutateAsync({ id: agencyId, data: form });
      setSuccess(true);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not update agency settings."));
    }
  };

  if (isLoading || !agency) {
    return (
      <PageWrapper className="flex items-center justify-center p-6">
        <p className="text-white/70">Loading...</p>
      </PageWrapper>
    );
  }

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <GlassCard className="w-full max-w-lg">
        <h1 className="text-2xl font-semibold mb-6">Agency Settings</h1>

        {canEdit ? (
          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <AnimatedInput
              label="Agency Name"
              type="text"
              value={form.name}
              onChange={handleChange("name")}
              required
            />
            <AnimatedInput
              label="Logo URL"
              type="url"
              value={form.logo_url}
              onChange={handleChange("logo_url")}
            />
            <AnimatedInput
              label="Website"
              type="url"
              value={form.website}
              onChange={handleChange("website")}
            />
            <AnimatedInput
              label="Phone"
              type="tel"
              value={form.phone}
              onChange={handleChange("phone")}
            />

            {error && <p className="text-red-400 text-sm">{error}</p>}
            {success && (
              <p className="text-green-400 text-sm">Settings saved.</p>
            )}

            <GradientButton
              type="submit"
              disabled={updateAgency.isPending}
              className="w-full"
            >
              {updateAgency.isPending ? "Saving..." : "Save Changes"}
            </GradientButton>
          </form>
        ) : (
          <dl className="space-y-4">
            <div>
              <dt className="text-sm text-gray-500">Agency Name</dt>
              <dd className="text-lg">{agency.name}</dd>
            </div>
            <div>
              <dt className="text-sm text-gray-500">Website</dt>
              <dd className="text-lg">{agency.website ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-sm text-gray-500">Phone</dt>
              <dd className="text-lg">{agency.phone ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-sm text-gray-500">Plan</dt>
              <dd className="text-lg">{agency.plan}</dd>
            </div>
          </dl>
        )}
      </GlassCard>
    </PageWrapper>
  );
}
