import { describe, expect, it } from "vitest";

import { buildCsp, generateNonce } from "./csp";

const directive = (csp: string, name: string) =>
  csp
    .split(";")
    .map((d) => d.trim())
    .find((d) => d.startsWith(`${name} `));

describe("buildCsp", () => {
  const nonce = "dGVzdC1ub25jZQ==";
  const csp = buildCsp({ nonce });

  it("puts the nonce in script-src and style-src", () => {
    expect(directive(csp, "script-src")).toContain(`'nonce-${nonce}'`);
    expect(directive(csp, "style-src")).toContain(`'nonce-${nonce}'`);
  });

  it("never allows unsafe-inline for scripts or style elements", () => {
    expect(directive(csp, "script-src")).not.toContain("unsafe-inline");
    expect(directive(csp, "style-src")).not.toContain("unsafe-inline");
  });

  it("allows inline style ATTRIBUTES only (React SSR emits them)", () => {
    expect(directive(csp, "style-src-attr")).toBe("style-src-attr 'unsafe-inline'");
  });

  it("uses strict-dynamic and no unsafe-eval in production", () => {
    expect(directive(csp, "script-src")).toContain("'strict-dynamic'");
    expect(csp).not.toContain("unsafe-eval");
  });

  it("adds unsafe-eval in development only", () => {
    const dev = buildCsp({ nonce, isDev: true });
    expect(directive(dev, "script-src")).toContain("'unsafe-eval'");
    expect(directive(buildCsp({ nonce, isDev: false }), "script-src")).not.toContain("unsafe-eval");
  });

  it("development relaxes style elements only (Turbopack injects un-nonced <style>)", () => {
    const dev = buildCsp({ nonce, isDev: true });
    expect(directive(dev, "style-src")).toBe("style-src 'self' 'unsafe-inline'");
    // Scripts are never relaxed: nonce + strict-dynamic, no unsafe-inline.
    expect(directive(dev, "script-src")).toContain(`'nonce-${nonce}'`);
    expect(directive(dev, "script-src")).toContain("'strict-dynamic'");
    expect(directive(dev, "script-src")).not.toContain("unsafe-inline");
    // Production keeps nonce-only style elements.
    expect(directive(csp, "style-src")).toBe(`style-src 'self' 'nonce-${nonce}'`);
  });

  it("locks down everything else and omits upgrade-insecure-requests (local HTTP)", () => {
    expect(directive(csp, "default-src")).toBe("default-src 'self'");
    expect(directive(csp, "connect-src")).toBe("connect-src 'self'");
    expect(directive(csp, "img-src")).toBe("img-src 'self' data: blob:");
    expect(directive(csp, "font-src")).toBe("font-src 'self'");
    expect(directive(csp, "object-src")).toBe("object-src 'none'");
    expect(directive(csp, "base-uri")).toBe("base-uri 'self'");
    expect(directive(csp, "form-action")).toBe("form-action 'self'");
    expect(directive(csp, "frame-ancestors")).toBe("frame-ancestors 'none'");
    expect(csp).not.toContain("upgrade-insecure-requests");
  });
});

describe("generateNonce", () => {
  it("is base64, long enough and unique per call", () => {
    const a = generateNonce();
    const b = generateNonce();
    expect(a).toMatch(/^[A-Za-z0-9+/]{22}==$/);
    expect(a).not.toBe(b);
  });
});
