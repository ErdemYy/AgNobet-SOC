"use client";

import { createContext, use, useCallback, useMemo, useRef, useState, type ReactNode } from "react";

import { apiRequest, isUnauthorized, type ApiCall, type ApiResult, type RequestFn } from "@/lib/api";
import { logout as apiLogout, type Role, type Session, type UserOut } from "@/lib/auth";

export type AuthState =
  | { status: "authenticated"; session: Session }
  | { status: "anonymous" }
  /** The session ended (idle/absolute timeout, revoked, or the user was changed). */
  | { status: "expired" };

export interface SessionContextValue {
  state: AuthState;
  user: UserOut | null;
  role: Role | null;
  isAdmin: boolean;
  csrfToken: string | null;
  /** Switches the UI to the "session expired" state (e.g. after any 401). */
  expire: () => void;
  /**
   * Same-origin API call that attaches the CSRF token on unsafe methods and
   * flips the app to the expired state when the API answers 401.
   */
  request: RequestFn;
  /** Revokes the session server-side. Resolves true when the server confirmed. */
  logout: () => Promise<boolean>;
}

const ANONYMOUS: AuthState = { status: "anonymous" };

const fallback: SessionContextValue = {
  state: ANONYMOUS,
  user: null,
  role: null,
  isAdmin: false,
  csrfToken: null,
  expire: () => {},
  request: (path, init) => apiRequest(path, init),
  logout: async () => true,
};

const SessionContext = createContext<SessionContextValue>(fallback);

/**
 * Holds the signed-in user for client components. The initial session is
 * verified server-side (server components forward the cookie to the API); the
 * browser itself can never read the HttpOnly cookie. The role shown here is
 * for rendering only: every API call is authorised by the server regardless.
 */
export function SessionProvider({
  initialSession,
  fetchImpl,
  children,
}: {
  initialSession: Session | null;
  fetchImpl?: typeof fetch;
  children: ReactNode;
}) {
  const [state, setState] = useState<AuthState>(initialSession ? { status: "authenticated", session: initialSession } : ANONYMOUS);
  const csrfRef = useRef<string | null>(initialSession?.csrf_token ?? null);

  const expire = useCallback(() => {
    csrfRef.current = null;
    setState((prev) => (prev.status === "authenticated" ? { status: "expired" } : prev));
  }, []);

  const request = useCallback<RequestFn>(
    async <T,>(path: string, init: ApiCall<T>): Promise<ApiResult<T>> => {
      const result = await apiRequest<T>(path, {
        method: init.method ?? "GET",
        body: init.body,
        csrfToken: csrfRef.current,
        parse: init.parse,
        signal: init.signal,
        uploadName: init.uploadName,
        timeoutMs: init.timeoutMs,
        fetchImpl,
      });
      if (!result.ok && isUnauthorized(result.failure)) expire();
      return result;
    },
    [expire, fetchImpl],
  );

  const logout = useCallback(async () => {
    const result = await apiLogout(csrfRef.current, fetchImpl ? { fetchImpl } : {});
    // 401 means the session is already gone: the end state is the same.
    const done = result.ok || isUnauthorized(result.failure);
    if (done) {
      csrfRef.current = null;
      setState(ANONYMOUS);
    }
    return done;
  }, [fetchImpl]);

  const value = useMemo<SessionContextValue>(() => {
    const session = state.status === "authenticated" ? state.session : null;
    return {
      state,
      user: session?.user ?? null,
      role: session?.user.role ?? null,
      isAdmin: session?.user.role === "admin",
      csrfToken: session?.csrf_token ?? null,
      expire,
      request,
      logout,
    };
  }, [state, expire, request, logout]);

  return <SessionContext value={value}>{children}</SessionContext>;
}

/** Outside a provider this yields an anonymous, inert context (never an admin). */
export function useSession(): SessionContextValue {
  return use(SessionContext);
}
