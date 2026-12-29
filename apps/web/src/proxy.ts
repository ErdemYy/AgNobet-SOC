import { NextResponse, type NextRequest } from "next/server";

import { buildCsp, generateNonce } from "@/lib/csp";
import { isProtectedPath, loginUrl, SESSION_COOKIE } from "@/lib/safe-redirect";
import { hostAllowed, servedHosts } from "@/lib/web-host";

/** Requests that are not a page: the API/health rewrites (also the event stream), build assets and the icon. */
const NOT_A_PAGE = /^\/(?:api\/|health\/|_next\/static|_next\/image|favicon\.ico)/;

const HOSTS = servedHosts({
  windowsLive: process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1",
  port: process.env.PORT,
  allowed: process.env.AGNOBET_WEB_ALLOWED_HOSTS,
});

/**
 * 1. The address: every request, whatever it asks for, must name a host this server is meant for. A page of another
 *    name that resolves to this computer gets nothing (no page, no data, no asset).
 * 2. Route protection — UX only. Anonymous visitors (no session cookie) are
 *    sent to /login before any protected page renders. The API remains the
 *    real enforcement point: server components verify the session with it and
 *    every data call is authorised server-side.
 * 3. Per-request nonce CSP, forwarded to the renderer through request headers
 *    so Next.js stamps the nonce on its own scripts and styles.
 */
export function proxy(request: NextRequest) {
  if (!hostAllowed(request.headers, HOSTS))
    return new NextResponse("421 · Bu adres sunulmuyor / This address is not served\n",
      { status: 421, headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" } });

  const { pathname, search } = request.nextUrl;
  const prefetch = request.headers.has("next-router-prefetch") || request.headers.get("purpose") === "prefetch";
  if (prefetch || NOT_A_PAGE.test(pathname)) return NextResponse.next();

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

export const config = { matcher: "/:path*" };
