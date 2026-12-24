import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { tr } from "@/i18n/dictionaries/tr";
import { headerOf, json, makeSession, stubFetch } from "@/test-utils";

import { AuthGate } from "./auth-gate";
import { SessionProvider, useSession } from "./session-provider";
import { Forbidden, SessionExpired } from "./states";

vi.mock("next/navigation", () => ({ usePathname: () => "/sensors" }));

function Probe() {
  const { state, role, isAdmin, csrfToken, request } = useSession();
  return (
    <div>
      <p data-testid="status">{state.status}</p>
      <p data-testid="role">{role ?? "none"}</p>
      <p data-testid="admin">{String(isAdmin)}</p>
      <p data-testid="csrf">{csrfToken ?? "none"}</p>
      <button onClick={() => void request("/api/v1/sensors", { parse: (v) => v })}>get</button>
      <button onClick={() => void request("/api/v1/admin/users", { method: "POST", body: { a: 1 }, parse: (v) => v })}>post</button>
    </div>
  );
}

function ui(role: "admin" | "analyst" | null, fetchImpl: ReturnType<typeof stubFetch>) {
  return render(
    <SessionProvider initialSession={role ? makeSession(role) : null} fetchImpl={fetchImpl as unknown as typeof fetch}>
      <AuthGate labels={tr.auth.states}>
        <Probe />
      </AuthGate>
    </SessionProvider>,
  );
}

describe("SessionProvider", () => {
  it("exposes the server-verified user, role and CSRF token", () => {
    ui("analyst", stubFetch({}));
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");
    expect(screen.getByTestId("role")).toHaveTextContent("analyst");
    expect(screen.getByTestId("admin")).toHaveTextContent("false");
    expect(screen.getByTestId("csrf")).toHaveTextContent("csrf-analyst");
  });

  it("starts anonymous without a session", () => {
    ui(null, stubFetch({}));
    expect(screen.getByTestId("status")).toHaveTextContent("anonymous");
    expect(screen.getByTestId("admin")).toHaveTextContent("false");
  });

  it("attaches the CSRF token on unsafe requests only", async () => {
    const f = stubFetch({
      "GET /api/v1/sensors": () => json(200, { ok: 1 }),
      "POST /api/v1/admin/users": () => json(201, { ok: 1 }),
    });
    ui("admin", f);
    fireEvent.click(screen.getByText("get"));
    fireEvent.click(screen.getByText("post"));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(2));
    const get = f.mock.calls.find(([u]) => String(u).includes("sensors"))!;
    const post = f.mock.calls.find(([u]) => String(u).includes("admin/users"))!;
    expect(headerOf(get[1], "X-CSRF-Token")).toBeUndefined();
    expect(headerOf(post[1], "X-CSRF-Token")).toBe("csrf-admin");
    expect(post[1]?.credentials).toBe("same-origin");
  });

  it("switches to the expired state on any 401 and replaces the module content", async () => {
    const f = stubFetch({ "GET /api/v1/sensors": () => json(401, { error: "session_expired" }) });
    ui("analyst", f);
    fireEvent.click(screen.getByText("get"));
    const expired = await screen.findByTestId("session-expired");
    expect(expired).toHaveTextContent(tr.auth.states.expiredTitle);
    // Stale content is gone and the link returns to login for the current path.
    expect(screen.queryByTestId("role")).toBeNull();
    expect(screen.getByTestId("session-expired-login")).toHaveAttribute("href", "/login?next=%2Fsensors&reason=expired");
  });

  it("does NOT expire the session on 403 forbidden", async () => {
    const f = stubFetch({ "GET /api/v1/sensors": () => json(403, { error: "forbidden" }) });
    ui("analyst", f);
    fireEvent.click(screen.getByText("get"));
    await waitFor(() => expect(f).toHaveBeenCalled());
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");
  });
});

describe("state components", () => {
  it("Forbidden explains the denial and links back", () => {
    render(<Forbidden labels={tr.auth.states} />);
    expect(screen.getByTestId("forbidden")).toHaveTextContent(tr.auth.states.forbiddenTitle);
    expect(screen.getByRole("link", { name: tr.auth.states.forbiddenAction })).toHaveAttribute("href", "/command-center");
  });

  it("SessionExpired builds a safe login link", () => {
    render(<SessionExpired labels={tr.auth.states} next="//evil.com" />);
    expect(screen.getByTestId("session-expired-login")).toHaveAttribute("href", "/login?next=%2Fcommand-center&reason=expired");
  });
});
