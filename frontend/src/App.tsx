import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./context/AuthContext";
import { ProtectedRoute } from "./components/auth/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import ProfilePage from "./pages/ProfilePage";
import AuthCallbackPage from "./pages/AuthCallbackPage";
import AgencySettingsPage from "./pages/AgencySettingsPage";
import AgencyStaffPage from "./pages/AgencyStaffPage";
import ClientsListPage from "./pages/ClientsListPage";
import ClientNewPage from "./pages/ClientNewPage";
import ClientDetailPage from "./pages/ClientDetailPage";
import ClientEditPage from "./pages/ClientEditPage";
import DashboardPage from "./pages/DashboardPage";
import SettingsPage from "./pages/SettingsPage";
import ClientGbpPage from "./pages/ClientGbpPage";
import OnboardingInviteAcceptPage from "./pages/OnboardingInviteAcceptPage";
import ClientOnboardingWizardPage from "./pages/ClientOnboardingWizardPage";
import ClientPortalDashboardPage from "./pages/client-portal/ClientPortalDashboardPage";
import ClientPortalProfilePage from "./pages/client-portal/ClientPortalProfilePage";
import AiOnboardingDraftPage from "./pages/AiOnboardingDraftPage";
import ReviewsListPage from "./pages/ReviewsListPage";
import ReviewDetailPage from "./pages/ReviewDetailPage";
import PortalReviewsPage from "./pages/client-portal/PortalReviewsPage";
import AuditPage from "./pages/AuditPage";
import PortalAuditPage from "./pages/client-portal/PortalAuditPage";
import NotificationsPage from "./pages/NotificationsPage";

const queryClient = new QueryClient();

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/auth/callback" element={<AuthCallbackPage />} />
            <Route
              path="/onboarding/invite/:token"
              element={<OnboardingInviteAcceptPage />}
            />
            <Route
              path="/profile"
              element={
                <ProtectedRoute>
                  <ProfilePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:id/gbp"
              element={
                <ProtectedRoute>
                  <ClientGbpPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <DashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedRoute>
                  <SettingsPage />
                </ProtectedRoute>
              }
            />
            {/* TODO: module routes added here in Phase 2 (auth, client management, GBP connect, onboarding, dashboards, etc.) */}
            <Route
              path="/agency/settings"
              element={
                <ProtectedRoute>
                  <AgencySettingsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/agency/staff"
              element={
                <ProtectedRoute allowedRoles={["agency_owner", "agency_admin"]}>
                  <AgencyStaffPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients"
              element={
                <ProtectedRoute>
                  <ClientsListPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/new"
              element={
                <ProtectedRoute>
                  <ClientNewPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:id"
              element={
                <ProtectedRoute>
                  <ClientDetailPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:id/edit"
              element={
                <ProtectedRoute>
                  <ClientEditPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:id/onboarding"
              element={
                <ProtectedRoute>
                  <ClientOnboardingWizardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/portal"
              element={
                <ProtectedRoute allowedRoles={["client_owner"]}>
                  <ClientPortalDashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/portal/profile"
              element={
                <ProtectedRoute allowedRoles={["client_owner"]}>
                  <ClientPortalProfilePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:id/onboarding/ai-draft"
              element={
                <ProtectedRoute>
                  <AiOnboardingDraftPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:id/reviews"
              element={
                <ProtectedRoute>
                  <ReviewsListPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:clientId/reviews/:id"
              element={
                <ProtectedRoute>
                  <ReviewDetailPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/portal/reviews"
              element={
                <ProtectedRoute allowedRoles={["client_owner"]}>
                  <PortalReviewsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients/:id/audit"
              element={
                <ProtectedRoute>
                  <AuditPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/portal/audit"
              element={
                <ProtectedRoute allowedRoles={["client_owner"]}>
                  <PortalAuditPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/notifications"
              element={
                <ProtectedRoute>
                  <NotificationsPage />
                </ProtectedRoute>
              }
            />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
