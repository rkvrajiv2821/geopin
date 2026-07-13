import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import type { UserRole } from "../../types/roles";
import { PageWrapper } from "../layout/PageWrapper";

interface ProtectedRouteProps {
  children: ReactNode;
  /** If provided, only users with one of these roles may view the route. */
  allowedRoles?: UserRole[];
}

/**
 * Route guard used by every module to gate authenticated pages.
 * - While the session is hydrating, shows a loading state.
 * - If there is no authenticated user, redirects to /login.
 * - If `allowedRoles` is set and the user's role isn't included,
 *   redirects to /dashboard.
 */
export function ProtectedRoute({ children, allowedRoles }: ProtectedRouteProps) {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <PageWrapper className="flex items-center justify-center">
        <p className="text-white/70">Loading...</p>
      </PageWrapper>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
}
