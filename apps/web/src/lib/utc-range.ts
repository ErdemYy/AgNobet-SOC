const wallClock = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::(\d{2})(?:\.(\d{1,3}))?)?$/;

/** A datetime-local control whose label explicitly specifies UTC. */
export function utcInputToIso(value: string): string | null {
  const match = wallClock.exec(value);
  if (!match || value.startsWith("0000")) return null;
  const expected = `${value.slice(0, 16)}:${match[1] ?? "00"}.${(match[2] ?? "").padEnd(3, "0")}Z`;
  const date = new Date(expected);
  return Number.isFinite(date.getTime()) && date.toISOString() === expected ? expected : null;
}

/** Shared links require an explicit offset. Preserve invalid values for validation. */
export function utcQueryBound(value: string): string {
  const match = /^(.*)(Z|[+-]\d{2}:\d{2})$/.exec(value);
  if (!match?.[1] || !utcInputToIso(match[1])) return value;
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return value;
  const iso = date.toISOString();
  return utcInputToIso(iso.slice(0, -1)) ? iso : value;
}

export function validUtcRange({ since, until }: { since: string; until: string }): boolean {
  const start = since ? utcQueryBound(since) : "";
  const end = until ? utcQueryBound(until) : "";
  return (!start || utcInputToIso(start.slice(0, -1)) === start)
    && (!end || utcInputToIso(end.slice(0, -1)) === end)
    && (!start || !end || start <= end);
}
