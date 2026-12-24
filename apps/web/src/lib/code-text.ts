/**
 * The text of a server code. A code without a text of its own becomes `other`, a plain sentence, never the code itself:
 * not on the screen, not in a title and not in an accessible name. Keep the code in a `data-code` attribute for support.
 */
export function codeText(texts: object, code: string | null | undefined, other: string, empty = "—"): string {
  if (code === null || code === undefined || code === "") return empty;
  const text = Object.hasOwn(texts, code) ? (texts as Record<string, unknown>)[code] : undefined;
  return typeof text === "string" ? text : other;
}
