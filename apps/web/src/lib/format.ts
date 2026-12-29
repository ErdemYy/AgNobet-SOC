import { LOCAL_CLOCK, localStamp } from "./clock-zone";

/** Replaces `{name}` placeholders. Unknown placeholders are left untouched. */
export function format(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (match, key: string) => (key in vars ? String(vars[key]) : match));
}

const pad = (n: number) => String(n).padStart(2, "0");

/** A timestamp without milliseconds: UTC and told so, or in the Windows edition the clock of the computer. Shown only for
 * records that the browser itself has read, so the server never renders another zone. */
export function formatDateTime(iso: string | null | undefined, empty = "—"): string {
  if (!iso) return empty;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  if (LOCAL_CLOCK) return localStamp(d);
  return (
    `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ` +
    `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())} UTC`
  );
}
