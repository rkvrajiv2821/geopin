import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { ProtectedRoute } from "../../components/auth/ProtectedRoute";
import { AuthContext } from "../../context/AuthContext";
import type { AuthContextType } from "../../context/AuthContext";

const noop = async (): Promise<void> => {};

function renderProtectedRoute(authValue: AuthContextType) {
  return render(
    <AuthContext.Provider value={authValue}>
      <MemoryRouter initialEntries={["/protected"]}>
        <Routes>
          <Route
            path="/protected"
            element={
              <ProtectedRoute>
                <div>Secret Content</div>
              </ProtectedRoute>
            }
          />
          <Route path="/login" element={<div>Login Page</div>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>
  );
}

describe("ProtectedRoute", () => {
  it("redirects to /login when there is no authenticated user", () => {
    renderProtectedRoute({
      user: null,
      isLoading: false,
      login: noop,
      loginWithTokens: noop,
      logout: noop,
      register: noop,
      refetchUser: noop,
    });

    expect(screen.getByText("Login Page")).toBeInTheDocument();
    expect(screen.queryByText("Secret Content")).not.toBeInTheDocument();
  });

  it("shows a loading state while the session is hydrating", () => {
    renderProtectedRoute({
      user: null,
      isLoading: true,
      login: noop,
      loginWithTokens: noop,
      logout: noop,
      register: noop,
      refetchUser: noop,
    });

    expect(screen.getByText(/loading/i)).toBeInTheDocument();
    expect(screen.queryByText("Login Page")).not.toBeInTheDocument();
  });

  it("renders the protected content when a user is present", () => {
    renderProtectedRoute({
      user: {
        id: 1,
        email: "owner@acme-agency.com",
        full_name: "Acme Owner",
        role: "agency_owner",
        agency_id: 1,
        client_business_id: null,
        is_active: true,
        is_verified: true,
      },
      isLoading: false,
      login: noop,
      loginWithTokens: noop,
      logout: noop,
      register: noop,
      refetchUser: noop,
    });

    expect(screen.getByText("Secret Content")).toBeInTheDocument();
  });
});
