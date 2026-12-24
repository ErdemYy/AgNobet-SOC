/**
 * How full a table is, in the reader's number format: a real zero is "%0", a tiny share is "<%0,1" and an almost full
 * table is never rounded up to full. Null when there is no limit to compare with.
 */
export function capacityShare(items: number, limit: number, locale: string): string | null {
  if (!Number.isFinite(items) || !Number.isFinite(limit) || items < 0 || limit <= 0) return null;
  const share = items / limit;
  const shown = share >= 1 ? share : share > 0 ? Math.min(Math.max(share, 0.001), 0.999) : 0;
  return (share > 0 && share < 0.001 ? "<" : "") + shown.toLocaleString(locale, { style: "percent", maximumFractionDigits: 1 });
}
