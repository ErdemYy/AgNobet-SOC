/**
 * Content-Security-Policy builder (nonce-based, per request). Kept free of
 * Next.js imports so it is unit-testable.
 *
 * * `script-src` has no `unsafe-inline`; `'strict-dynamic'` lets the nonced
 *   Next.js bootstrap load its chunks. `'unsafe-eval'` is allowed in
 *   development only (React debugging needs it).
 * * `style-src-attr 'unsafe-inline'` covers `style="…"` attributes that React
 *   server rendering emits; `<style>` elements and stylesheets stay nonce/self.
 * * No `upgrade-insecure-requests`: local development runs on plain HTTP.
 * * Development only: the Turbopack dev runtime injects `<style>` elements
 *   from the client without the nonce (CSS/HMR), so `style-src` becomes
 *   `'self' 'unsafe-inline'` there. The nonce must then be omitted, because
 *   browsers ignore `'unsafe-inline'` whenever a nonce is present. Scripts keep
 *   nonce + `'strict-dynamic'` in every mode; production styles stay nonce-only.
 */
export function generateNonce(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  let binary = "";
  for (const b of bytes) binary += String.fromCharCode(b);
  return btoa(binary);
}

export function buildCsp({ nonce, isDev = false }: { nonce: string; isDev?: boolean }): string {
  const directives = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    isDev ? "style-src 'self' 'unsafe-inline'" : `style-src 'self' 'nonce-${nonce}'`,
    "style-src-attr 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ];
  return directives.join("; ");
}
