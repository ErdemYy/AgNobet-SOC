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

const COMMON = {
  tr: { network_error: "Sunucuya ulaşılamadı. Yeniden deneyin.", malformed_response: "Sunucunun yanıtı okunamadı. Yeniden deneyin.",
    rate_limited: "Çok sık istek gönderildi. Kısa süre sonra yeniden deneyin.", forbidden: "Bu işlem için yetkiniz yok.",
    capture_busy: "Önce çalışan izlemeyi durdurun.", computer_only: "Bu işlem tabletten yapılamaz. Bunun için bilgisayarı kullanın.", other: "İşlem tamamlanamadı. Yeniden deneyin." },
  en: { network_error: "The server could not be reached. Try again.", malformed_response: "The server's answer could not be read. Try again.",
    rate_limited: "Too many requests were sent. Try again shortly.", forbidden: "You are not allowed to do this.",
    capture_busy: "Stop the running monitoring first.", computer_only: "This cannot be done from a tablet. Use the computer for this.", other: "The action could not be completed. Try again." },
};
/** A sentence for a failure code, never the code itself. Keep the code in a `data-code` attribute for support. */
export function plainError(locale: "tr" | "en", code: string, texts: Readonly<Record<string, string>> = {}): string {
  const common: Record<string, string> = COMMON[locale];
  return Object.hasOwn(texts, code) ? texts[code]! : Object.hasOwn(common, code) ? common[code]! : texts.other ?? COMMON[locale].other;
}
