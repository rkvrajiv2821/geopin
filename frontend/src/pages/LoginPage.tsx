import { Link } from "react-router-dom";
import { PageWrapper } from "../components/layout/PageWrapper";
import { MeshBackground } from "../components/layout/MeshBackground";
import { GlassCard } from "../components/ui/GlassCard";
import { LoginForm } from "../components/auth/LoginForm";
import { GoogleLoginButton } from "../components/auth/GoogleLoginButton";

export default function LoginPage() {
  return (
    <PageWrapper className="flex items-center justify-center p-6">
      <MeshBackground />
      <GlassCard className="w-full max-w-md">
        <h1 className="text-2xl font-semibold text-white mb-1 text-center">
          Welcome back
        </h1>
        <p className="text-white/60 text-sm mb-6 text-center">
          Sign in to your GeoPin AI account
        </p>

        <LoginForm />

        <div className="my-6 flex items-center gap-3">
          <div className="h-px flex-1 bg-white/20" />
          <span className="text-white/50 text-xs uppercase">or</span>
          <div className="h-px flex-1 bg-white/20" />
        </div>

        <GoogleLoginButton />

        <p className="text-white/60 text-sm text-center mt-6">
          Don&apos;t have an account?{" "}
          <Link to="/register" className="text-brand-300 hover:text-brand-200 font-medium">
            Create one
          </Link>
        </p>
      </GlassCard>
    </PageWrapper>
  );
}
