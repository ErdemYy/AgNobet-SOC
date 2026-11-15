import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { vi } from "vitest";

import { SessionProvider } from "@/components/auth/session-provider";
import type { Role, Session, UserOut } from "@/lib/auth";

/** Test helpers (unit tests only: network is always a stub, never the real API). */
export function makeUser(role: Role, overrides: Partial<UserOut> = {}): UserOut {
  return {
    id: role === "admin" ? "00000000-0000-4000-8000-0000000000a1" : "00000000-0000-4000-8000-0000000000b2",
    username: `${role}.test`,
    display_name: role === "admin" ? "Ada Admin" : "Ana Analist",
    role,
    is_active: true,
    created_at: "2026-11-14T10:00:00Z",
    last_login_at: "2026-11-14T11:00:00Z",
    password_changed_at: "2026-11-14T10:00:00Z",
    ...overrides,
  };
}

export function makeSession(role: Role): Session {
  return {
    user: makeUser(role),
    csrf_token: `csrf-${role}`,
    idle_expires_at: "2026-11-14T12:30:00Z",
    absolute_expires_at: "2026-11-14T22:00:00Z",
  };
}

export const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });

export type Route = (url: URL, init: RequestInit) => Response | Promise<Response>;

/** A fetch stub routed by `METHOD /path` (query ignored for matching). Unmatched calls are 404s. */
export function stubFetch(routes: Record<string, Route>) {
  const fn = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const key = `${(init.method ?? "GET").toUpperCase()} ${url.pathname}`;
    const route = routes[key];
    return route ? route(url, init) : json(404, { error: "not_found" });
  });
  return fn;
}

export function renderWithSession(ui: ReactElement, role: Role | null, fetchImpl?: typeof fetch) {
  return render(
    <SessionProvider initialSession={role ? makeSession(role) : null} {...(fetchImpl ? { fetchImpl } : {})}>
      {ui}
    </SessionProvider>,
  );
}

export const headerOf = (init: RequestInit | undefined, name: string): string | undefined =>
  (init?.headers as Record<string, string> | undefined)?.[name];
