import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth/AuthContext";

const STOCK = [
  { id: 1, blood_group: "A+", units: 12, updated_at: "2026-01-01T00:00:00Z" },
  { id: 2, blood_group: "O-", units: 0, updated_at: "2026-01-01T00:00:00Z" },
];

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url) => {
      const body = String(url).includes("/stock/") ? STOCK : { count: 0, results: [] };
      return new Response(JSON.stringify(body), { status: 200 });
    })
  );
});

afterEach(() => vi.unstubAllGlobals());

const renderAt = (path) =>
  render(
    <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>
  );

test("home page shows live blood stock", async () => {
  renderAt("/");
  expect(await screen.findByText("A+")).toBeInTheDocument();
  expect(screen.getByText("12")).toBeInTheDocument();
  expect(screen.getByText("out of stock")).toBeInTheDocument();
});

test("protected pages send logged-out users to login", async () => {
  renderAt("/staff/requests");
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
});

test("unknown routes show a 404 page", () => {
  renderAt("/does-not-exist");
  expect(screen.getByText("Page not found")).toBeInTheDocument();
});
