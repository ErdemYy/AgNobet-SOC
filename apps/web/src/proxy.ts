import { NextResponse, type NextRequest } from "next/server";

import { buildCsp, generateNonce } from "@/lib/csp";
import { isProtectedPath, loginUrl, SESSION_COOKIE } from "@/lib/safe-redirect";

/**
 * 1. Route protection — UX only. Anonymous visitors (no session cookie) are
 *    sent to /login before any protected page renders. The API remains the
 *    real enforcement point: server components verify the session with it and
 *    every data call is authorised server-side.
 * 2. Per-request nonce CSP, forwarded to the renderer through request headers
 *    so Next.js stamps the nonce on its own scripts and styles.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  if (isProtectedPath(pathname) && !request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.redirect(new URL(loginUrl(`${pathname}${search}`), request.url));
  }

  const nonce = generateNonce();
  const csp = buildCsp({ nonce, isDev: process.env.NODE_ENV === "development" });

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  matcher: [
    {
      // Pages only: skip the API/health rewrites, build assets and the favicon.
      source: "/((?!api/|health/|_next/static|_next/image|favicon.ico).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
