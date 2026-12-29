/**
 * Which `Host` this web server answers to.
 *
 * The rewrite to the API replaces the header, so the API cannot see what the browser asked for: the check has to be
 * made here. The Windows application listens on 127.0.0.1 only and its API accepts sign-in from that origin only, so
 * exactly that address is served. The tablet link asks for the same address on the tablet's behalf. Any other
 * deployment names its hosts in AGNOBET_WEB_ALLOWED_HOSTS; without that the reverse proxy in front stays responsible.
 */
export interface HostSettings { windowsLive: boolean; port: string | undefined; allowed: string | undefined }

/** `name:port` in one spelling, or null when the header is not a plain host. The port may only be left out for 80. */
export function normalHost(raw: string | null | undefined): string | null {
  if (!raw || raw.length > 255) return null;
  const m = /^(\[[0-9a-f:.]+\]|[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)(?::(\d{1,5}))?$/i.exec(raw);
  if (!m) return null;
  const port = m[2] === undefined ? 80 : Number(m[2]);
  return port >= 1 && port <= 65_535 ? `${m[1]!.toLowerCase()}:${port}` : null;
}

/** The hosts that are served, or null when this build does not decide it. Throws on a list that cannot be read. */
export function servedHosts({ windowsLive, port, allowed }: HostSettings): Set<string> | null {
  if (allowed?.trim()) {
    const hosts = allowed.split(",").map((h) => normalHost(h.trim()));
    if (hosts.some((h) => h === null)) throw new Error("AGNOBET_WEB_ALLOWED_HOSTS must be a list of host[:port] without wildcards");
    return new Set(hosts as string[]);
  }
  return windowsLive ? new Set([`127.0.0.1:${port || "3000"}`]) : null;
}

/** A forwarded host is never a permission: one that names another address than `Host` is refused. */
export function hostAllowed(headers: Headers, hosts: Set<string> | null): boolean {
  if (!hosts) return true;
  const host = normalHost(headers.get("host"));
  if (!host || !hosts.has(host)) return false;
  const forwarded = headers.get("x-forwarded-host");
  return (forwarded === null || normalHost(forwarded) === host) && !headers.has("forwarded");
}
