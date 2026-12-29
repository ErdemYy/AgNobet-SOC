import { describe, expect, it } from "vitest";

import { hostAllowed, normalHost, servedHosts } from "./web-host";

const pc = servedHosts({ windowsLive: true, port: "47631", allowed: undefined });
const ask = (host: string | null, more: Record<string, string> = {}) =>
  hostAllowed(new Headers({ ...(host === null ? {} : { host }), ...more }), pc);

describe("web host", () => {
  it("serves the one address the Windows API accepts, also for the link that asks on a tablet's behalf", () => {
    expect(ask("127.0.0.1:47631")).toBe(true);
    expect(ask("127.0.0.1:47631", { "x-forwarded-host": "127.0.0.1:47631" })).toBe(true);
  });
  it.each(["evil.example", "evil.example:47631", "localhost:47631", "[::1]:47631", "127.0.0.1", "127.0.0.1:80", "127.0.0.1:47632",
    "127.0.0.1:47631.evil.example", "evil.example@127.0.0.1:47631", "127.0.0.1:47631/x", "127.0.0.1:47631,evil.example",
    "127.1:47631", "2130706433:47631", "0.0.0.0:47631", "192.168.1.20:47643", " ", "", "a".repeat(300)])("refuses %j", (host) => {
    expect(ask(host)).toBe(false);
  });
  it("refuses a missing host and never believes a forwarding header", () => {
    expect(ask(null)).toBe(false);
    expect(ask("evil.example", { "x-forwarded-host": "127.0.0.1:47631" })).toBe(false);
    expect(ask("127.0.0.1:47631", { "x-forwarded-host": "evil.example" })).toBe(false);
    expect(ask("127.0.0.1:47631", { forwarded: "host=evil.example" })).toBe(false);
  });
  it("other builds decide it themselves, by an exact list", () => {
    expect(servedHosts({ windowsLive: false, port: "3000", allowed: undefined })).toBeNull();
    const own = servedHosts({ windowsLive: false, port: "3000", allowed: "soc.example, [::1]:3000" });
    expect(hostAllowed(new Headers({ host: "SOC.example" }), own)).toBe(true);
    expect(hostAllowed(new Headers({ host: "[::1]:3000" }), own)).toBe(true);
    expect(hostAllowed(new Headers({ host: "127.0.0.1:3000" }), own)).toBe(false);
    expect(() => servedHosts({ windowsLive: false, port: "3000", allowed: "*.example" })).toThrow();
  });
  it("reads a host in one spelling only", () => {
    expect(normalHost("LocalHost:3000")).toBe("localhost:3000");
    expect(normalHost("host:0")).toBeNull();
    expect(normalHost("host:99999")).toBeNull();
    expect(normalHost("-a.example")).toBeNull();
  });
});
