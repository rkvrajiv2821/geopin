import { useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { AnimatedInput } from "../ui/AnimatedInput";
import { GradientButton } from "../ui/GradientButton";
import { extractErrorMessage } from "../../lib/errors";
import type { ClientBusinessInput } from "../../types/client";

interface ClientFormProps {
  /** Pre-fill values for editing an existing client. */
  initialValues?: Partial<ClientBusinessInput>;
  /** Called with the sanitized payload on submit. */
  onSubmit: (data: ClientBusinessInput) => Promise<void>;
  submitLabel?: string;
}

const EMPTY_FORM: ClientBusinessInput = {
  name: "",
  industry_hint: "",
  website_url: "",
  phone: "",
  address_line1: "",
  address_line2: "",
  city: "",
  state: "",
  postal_code: "",
  country: "",
};

/**
 * Shared create/edit form for ClientBusiness records. Used by both
 * ClientNewPage and ClientEditPage.
 */
export function ClientForm({
  initialValues,
  onSubmit,
  submitLabel = "Save",
}: ClientFormProps) {
  const [form, setForm] = useState<ClientBusinessInput>({
    ...EMPTY_FORM,
    ...initialValues,
  });
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleChange =
    (field: keyof ClientBusinessInput) =>
    (event: ChangeEvent<HTMLInputElement>) => {
      setForm((prev) => ({ ...prev, [field]: event.target.value }));
    };

  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>
  ): Promise<void> => {
    event.preventDefault();
    setError("");

    if (!form.name.trim()) {
      setError("Business name is required.");
      return;
    }

    // Omit blank optional fields so we don't overwrite existing data
    // with empty strings on partial updates.
    const payload: ClientBusinessInput = { name: form.name.trim() };
    (Object.keys(form) as (keyof ClientBusinessInput)[]).forEach((key) => {
      if (key === "name") return;
      const value = form[key];
      if (value !== undefined && value !== "") {
        payload[key] = value;
      }
    });

    setIsSubmitting(true);
    try {
      await onSubmit(payload);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not save client."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      <AnimatedInput
        label="Business Name"
        type="text"
        value={form.name}
        onChange={handleChange("name")}
        required
      />
      <AnimatedInput
        label="Industry"
        type="text"
        value={form.industry_hint}
        onChange={handleChange("industry_hint")}
      />
      <AnimatedInput
        label="Website"
        type="url"
        value={form.website_url}
        onChange={handleChange("website_url")}
      />
      <AnimatedInput
        label="Phone"
        type="tel"
        value={form.phone}
        onChange={handleChange("phone")}
      />
      <AnimatedInput
        label="Address Line 1"
        type="text"
        value={form.address_line1}
        onChange={handleChange("address_line1")}
      />
      <AnimatedInput
        label="Address Line 2"
        type="text"
        value={form.address_line2}
        onChange={handleChange("address_line2")}
      />
      <div className="grid grid-cols-2 gap-4">
        <AnimatedInput
          label="City"
          type="text"
          value={form.city}
          onChange={handleChange("city")}
        />
        <AnimatedInput
          label="State"
          type="text"
          value={form.state}
          onChange={handleChange("state")}
        />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <AnimatedInput
          label="Postal Code"
          type="text"
          value={form.postal_code}
          onChange={handleChange("postal_code")}
        />
        <AnimatedInput
          label="Country"
          type="text"
          value={form.country}
          onChange={handleChange("country")}
        />
      </div>

      {error && <p className="text-red-400 text-sm">{error}</p>}

      <GradientButton type="submit" disabled={isSubmitting} className="w-full">
        {isSubmitting ? "Saving..." : submitLabel}
      </GradientButton>
    </form>
  );
}
