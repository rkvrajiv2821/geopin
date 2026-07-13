import { Link } from "react-router-dom";
import { PageWrapper } from "../../components/layout/PageWrapper";
import { MeshBackground } from "../../components/layout/MeshBackground";
import { GlassCard } from "../../components/ui/GlassCard";
import { useAuth } from "../../hooks/useAuth";

/**
 * Client portal home (/portal). Welcomes the logged-in client_owner and
 * links out to their profile/business status.
 */
export default function ClientPortalDashboardPage() {
  const { user } = useAuth();

  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <MeshBackground />
      <GlassCard className="w-full max-w-md text-center">
        <h1 className="text-2xl font-semibold text-white mb-2">
          Welcome{user?.full_name ? `, ${user.full_name}` : ""}
        </h1>
        <p className="text-white/60 text-sm mb-6">
          {user?.email
            ? `You're signed in as ${user.email}.`
            : "You're signed in to your client portal."}
        </p>
        <Link
          to="/portal/profile"
          className="text-brand-300 hover:text-brand-200 font-medium text-sm"
        >
          View your business profile &rarr;
        </Link>
      </GlassCard>
    </PageWrapper>
  );
}
