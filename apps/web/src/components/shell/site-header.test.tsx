import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { HealthProvider } from "@/components/health/health-provider";
import { commandLabels } from "@/i18n/command-center";
import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { headerOf, json, renderWithSession, stubFetch } from "@/test-utils";

import { SiteHeader } from "./site-header";

vi.mock("next/navigation", () => ({
  usePathname: () => "/telemetry",
  useRouter: () => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }),
}));
vi.mock("@/i18n/actions", () => ({ setLocale: vi.fn() }));

const labels = (dict = tr) => ({ nav: dict.nav, language: dict.language, status: dict.status, auth: dict.auth });

function ui(role: "admin" | "analyst" | null, fetchImpl?: typeof fetch, dict = tr) {
  return renderWithSession(
    <HealthProvider>
      <SiteHeader locale={dict === tr ? "tr" : "en"} labels={labels(dict)} />
    </HealthProvider>,
    role,
    fetchImpl,
  );
}

const navIds = () =>
  ["nav-telemetry", "nav-detections", "nav-incidents", "nav-intelligence", "nav-ml", "nav-sensors", "nav-users", "nav-audit"].filter((id) => screen.queryAllByTestId(id).length > 0);

describe("SiteHeader: role-gated navigation", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("without a session only the sign-in link is left", () => {
    ui(null);
    expect(navIds()).toEqual([]);
    expect(screen.getAllByTestId("login-link")[0]).toHaveTextContent(tr.auth.header.signIn);
    expect(screen.getAllByTestId("login-link")[0]).toHaveAttribute("href", "/login");
    expect(screen.queryByTestId("user-menu")).toBeNull();
    expect(screen.queryByTestId("logout")).toBeNull();
  });

  it("analysts get telemetry + sensors and NO admin links", () => {
    ui("analyst");
    expect(navIds()).toEqual(["nav-telemetry", "nav-detections", "nav-incidents", "nav-intelligence", "nav-ml", "nav-sensors"]);
    expect(screen.queryAllByTestId("nav-users")).toHaveLength(0);
    expect(screen.queryAllByTestId("nav-audit")).toHaveLength(0);
    expect(screen.getByTestId("user-name")).toHaveTextContent("Ana Analist");
    expect(screen.getAllByTestId("role-badge")[0]).toHaveTextContent(tr.auth.roles.analyst);
    expect(screen.getAllByTestId("role-badge")[0]).toHaveAttribute("data-role", "analyst");
  });

  it("admins additionally get users and audit", () => {
    ui("admin");
    expect(navIds()).toEqual(["nav-telemetry", "nav-detections", "nav-incidents", "nav-intelligence", "nav-ml", "nav-sensors", "nav-users", "nav-audit"]);
    expect(screen.getAllByTestId("nav-users")[0]).toHaveAttribute("href", "/admin/users");
    expect(screen.getAllByTestId("nav-audit")[0]).toHaveAttribute("href", "/admin/audit");
    expect(screen.getAllByTestId("role-badge")[0]).toHaveTextContent(tr.auth.roles.admin);
  });

  it("marks the current page", () => {
    ui("admin");
    expect(screen.getAllByTestId("nav-telemetry")[0]).toHaveAttribute("aria-current", "page");
    expect(screen.getAllByTestId("nav-sensors")[0]).not.toHaveAttribute("aria-current");
  });

  it("uses English labels in the English dictionary", () => {
    ui("analyst", undefined, en);
    expect(screen.getAllByTestId("role-badge")[0]).toHaveTextContent("Analyst");
    expect(screen.getAllByTestId("nav-sensors")[0]).toHaveTextContent("Data sources");
    expect(screen.getAllByTestId("nav-incidents")[0]).toHaveTextContent("Incidents");
    expect(screen.getAllByTestId("nav-intelligence")[0]).toHaveTextContent("Known threats");
  });

  it("offers the intelligence link to every signed-in role, in Turkish by default", () => {
    for (const role of ["analyst", "admin"] as const) {
      const view = ui(role);
      expect(screen.getAllByTestId("nav-intelligence")[0]).toHaveAttribute("href", "/intelligence");
      expect(screen.getAllByTestId("nav-intelligence")[0]).toHaveTextContent(commandLabels.tr.modules.threatIntel);
      view.unmount();
    }
  });

  it("offers the machine-learning link to every signed-in role, in Turkish and English, and never to anonymous visitors", () => {
    for (const role of ["analyst", "admin"] as const) {
      const view = ui(role);
      expect(screen.getAllByTestId("nav-ml")[0]).toHaveAttribute("href", "/ml");
      expect(screen.getAllByTestId("nav-ml")[0]).toHaveTextContent(commandLabels.tr.modules.mlCenter);
      view.unmount();
    }
    const en_ = ui("analyst", undefined, en);
    expect(screen.getAllByTestId("nav-ml")[0]).toHaveTextContent("Artificial intelligence");
    en_.unmount();
    ui(null);
    expect(screen.queryAllByTestId("nav-ml")).toHaveLength(0);
  });

  it("does not offer the intelligence link to anonymous visitors", () => {
    ui(null);
    expect(screen.queryAllByTestId("nav-intelligence")).toHaveLength(0);
  });

  it("offers the incidents link to every signed-in role, in Turkish by default", () => {
    ui("analyst");
    expect(screen.getAllByTestId("nav-incidents")[0]).toHaveAttribute("href", "/incidents");
    expect(screen.getAllByTestId("nav-incidents")[0]).toHaveTextContent(commandLabels.tr.modules.incidents);
  });

  it("has the sections in the top bar, and marks them in the menu so that a wide window does not repeat them", () => {
    ui("admin");
    for (const id of ["status", "analysis", "admin"] as const) {
      expect(screen.getByTestId(`nav-${id}`)).toHaveTextContent(commandLabels.tr.places[id]);
      expect(screen.queryByTestId(`nav-${id}-bottom`)).toBeNull();
      expect(screen.getByText(commandLabels.tr.places[id], { selector: "h3" }).closest("section")).toHaveAttribute("data-in-bar", "true");
    }
    expect(screen.getByText(commandLabels.tr.groups.help, { selector: "h3" }).closest("section")).not.toHaveAttribute("data-in-bar");
  });

  it("one menu holds everything else: it opens from both bars, takes the focus and gives it back on Escape", () => {
    ui("analyst");
    const [top, bottom] = screen.getAllByRole("button", { name: commandLabels.tr.more });
    expect(bottom).toBeDefined();
    for (const toggle of [top!, bottom!]) {
      expect(toggle).toHaveAttribute("aria-expanded", "false");
      expect(screen.queryByRole("button", { name: tr.auth.header.signOut })).toBeNull();       // closed: out of the tab order
      toggle.focus();
      fireEvent.click(toggle);
      expect(toggle).toHaveAttribute("aria-expanded", "true");
      expect(screen.getByRole("button", { name: tr.auth.header.signOut })).toBeVisible();
      expect(document.getElementById(toggle.getAttribute("aria-controls")!)?.contains(document.activeElement)).toBe(true);
      fireEvent.keyDown(document.activeElement!, { key: "Escape" });
      expect(toggle).toHaveAttribute("aria-expanded", "false");
      expect(document.activeElement).toBe(toggle);
    }
  });
});

describe("SiteHeader: sign out", () => {
  const original = window.location;

  beforeEach(() => {
    Object.defineProperty(window, "location", { configurable: true, value: { ...original, assign: vi.fn() } });
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
  });
  afterEach(() => {
    Object.defineProperty(window, "location", { configurable: true, value: original });
    vi.unstubAllGlobals();
  });

  it("POSTs the logout with the CSRF token, then goes to /login", async () => {
    const f = stubFetch({ "POST /api/v1/auth/logout": () => json(204, null) });
    ui("analyst", f as unknown as typeof fetch);
    fireEvent.click(screen.getAllByRole("button", { name: commandLabels.tr.more })[0]!);
    fireEvent.click(screen.getByRole("button", { name: tr.auth.header.signOut }));
    await waitFor(() => expect(window.location.assign).toHaveBeenCalledWith("/login"));
    // The shell also issues read-only GETs (notification count); find the logout call itself.
    const [url, init] = f.mock.calls.find(([u]) => u === "/api/v1/auth/logout")!;
    expect(url).toBe("/api/v1/auth/logout");
    expect(init?.method).toBe("POST");
    expect(headerOf(init, "X-CSRF-Token")).toBe("csrf-analyst");
  });

  it("stays put and shows an error when the server could not close the session", async () => {
    const f = stubFetch({ "POST /api/v1/auth/logout": () => json(503, { error: "auth_unavailable" }) });
    ui("admin", f as unknown as typeof fetch);
    fireEvent.click(screen.getAllByRole("button", { name: commandLabels.tr.more })[0]!);
    fireEvent.click(screen.getByRole("button", { name: tr.auth.header.signOut }));
    expect(await screen.findByTestId("logout-error")).toHaveTextContent(tr.auth.header.signOutFailed);
    expect(window.location.assign).not.toHaveBeenCalled();
  });

  it("renders without a provider as anonymous (never as an admin)", () => {
    render(
      <HealthProvider>
        <SiteHeader locale="tr" labels={labels()} />
      </HealthProvider>,
    );
    expect(screen.queryAllByTestId("nav-users")).toHaveLength(0);
  });
});
