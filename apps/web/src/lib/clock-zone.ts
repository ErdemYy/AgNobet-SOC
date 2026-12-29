import { utcInputToIso } from "./utc-range";

/** The Windows edition is read on the computer that it watches: times are told in the clock of that computer. The server
 * edition, whose readers may sit in different zones, keeps UTC and says so. The records themselves are always UTC. */
export const LOCAL_CLOCK = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";
const pad = (n: number) => String(n).padStart(2, "0");

/** "29.12.2026 12:16:00" */
export const localStamp = (d: Date) => `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;

/** What a `datetime-local` control shows for a filter kept in UTC, and back. An incomplete value is handed on as it is. */
export function toControl(utcWall: string, local = LOCAL_CLOCK): string {
  const iso = local && utcWall ? utcInputToIso(utcWall) : null;
  if (!iso) return utcWall;
  const d = new Date(iso);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
export function fromControl(value: string, local = LOCAL_CLOCK): string {
  const d = local && value ? new Date(value) : null;
  return d && Number.isFinite(d.getTime()) ? d.toISOString().slice(0, 16) : value;
}
/** The words of the server edition speak of UTC; in the Windows edition the same places show the clock of the computer. */
const WORDS: [string | RegExp, string][] = [
  [/\s*(\(UTC\)|\/ UTC)/g, ""],
  ["Zaman damgaları UTC'dir.", "Saatler bu bilgisayarın saatidir."], ["Timestamps are UTC.", "Times are in the clock of this computer."],
  ["Aynı aralığı farklı saat dilimlerinde paylaşmak için UTC girin.", "Saatleri bu bilgisayarın saatiyle girin."], ["Enter UTC to share the same range across time zones.", "Enter times in the clock of this computer."],
  ["Geçerli bir UTC aralığı girin. Saat dilimi ofseti içermeyen eski bağlantılardaki saatleri UTC olarak yeniden girin.", "Geçerli bir zaman aralığı girin."],
  ["Enter a valid UTC range. For older links without an offset, re-enter the times in UTC.", "Enter a valid time range."],
  ["UTC aralığını", "Zaman aralığını"], ["Check the UTC range", "Check the time range"],
];
export function clockWords<T>(labels: T, local = LOCAL_CLOCK): T {
  if (!local) return labels;
  const walk = (v: unknown): unknown => typeof v === "string" ? (v.includes("UTC") ? WORDS.reduce((s, [a, b]) => s.replace(a, b), v) : v)
    : Array.isArray(v) ? v.map(walk) : v !== null && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)])) : v;
  return walk(labels) as T;
}
