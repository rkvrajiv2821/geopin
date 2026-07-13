import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import LoginPage from "../../pages/LoginPage";
import { AuthContext } from "../../context/AuthContext";
import type { AuthContextType } from "../../context/AuthContext";

const noop = async (): Promise<void> => {};

const authValue: AuthContextType = {
  user: null,
  isLoading: false,
  login: noop,
  loginWithTokens: noop,
  logout: noop,
  register: noop,
  refetchUser: noop,
};

describe("LoginPage", () => {
  it("renders the login form fields and sign-in actions", () => {
    render(
      <AuthContext.Provider value={authValue}>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(screen.getByText("Email")).toBeInTheDocument();
    expect(screen.getByText("Password")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /continue with google/i })
    ).toBeInTheDocument();
    expect(screen.getByText(/create one/i)).toBeInTheDocument();
  });
});
