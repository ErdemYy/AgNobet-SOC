import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { apiOrigin } from "./api-origin";
import { parseSession, type Role, type Session } from "./auth";
import { loginUrl, SESSION_COOKIE } from "./safe-redirect";

/**
 * Server-side session verification. Server components forward the browser's
 * Cookie header to the API's `GET /api/v1/auth/session` (never cached). The
 * API is the single source of truth: this module only decides what to render.
 */
export type ServerSession =
  | { status: "ok"; session: Session }
  | { status: "unauthenticated"; expired: boolean }
  | { status: "unavailable" };

export async function getServerSession(): Promise<ServerSession> {
  // Forward only the session cookie (nothing else the browser sent) to the API.
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return { status: "unauthenticated", expired: false };
  const cookie = `${SESSION_COOKIE}=${token}`;

  let response: Response;
  try {
    response = await fetch(`${apiOrigin()}/api/v1/auth/session`, {
      method: "GET",
      cache: "no-store",
      headers: { Accept: "application/json", Cookie: cookie },
      signal: AbortSignal.timeout(5000),
    });
  } catch {
    return { status: "unavailable" };
  }

  if (response.status === 401) {
    let code = "";
    try {
      const body: unknown = await response.json();
      code = typeof body === "object" && body !== null && "error" in body ? String((body as { error: unknown }).error) : "";
    } catch {
      code = "";
    }
    return { status: "unauthenticated", expired: code === "session_expired" };
  }
  if (!response.ok) return { status: "unavailable" };

  try {
    const session = parseSession(await response.json());
    return session ? { status: "ok", session } : { status: "unavailable" };
  } catch {
    return { status: "unavailable" };
  }
}

export type PageAccess =
  | { kind: "ready"; session: Session }
  | { kind: "forbidden"; session: Session }
  | { kind: "unavailable" };

/**
 * Guard for protected pages. Redirects to /login (with the validated `next`)
 * when there is no valid session; reports `forbidden` for a role mismatch so
 * the page can render a 403 view WITHOUT any protected content.
 */
export async function guardPage(path: string, role: Role | "any" = "any"): Promise<PageAccess> {
  const result = await getServerSession();
  if (result.status === "unauthenticated") redirect(loginUrl(path, result.expired ? "expired" : undefined));
  if (result.status === "unavailable") return { kind: "unavailable" };
  if (role !== "any" && result.session.user.role !== role) return { kind: "forbidden", session: result.session };
  return { kind: "ready", session: result.session };
}
