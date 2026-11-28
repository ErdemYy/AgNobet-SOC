import { apiFailureCode, type ApiFailure } from "./api";

/**
 * Picks the user-facing text for an API failure from a per-module message map.
 * The map must contain `unknown` and `network_error`; unmapped API codes fall
 * back to `unknown`, never to the raw (English) code alone.
 */
export function errorMessage(messages: Record<string, string>, failure: ApiFailure): string {
  const code = apiFailureCode(failure);
  return Object.hasOwn(messages, code) ? messages[code]! : messages.unknown ?? failureDiagnostic(failure);
}

export function failureDiagnostic(failure: ApiFailure): string {
  if (failure.kind === "api") return `HTTP ${failure.status}`;
  return failure.kind === "network" ? "network_error" : "malformed_response";
}
