import { endReason } from "@/i18n/end-reasons";

export function EndReason({ code, locale }: { code: string; locale: string }) {
  const { category, text } = endReason(code, locale);
  return <span data-testid="end-reason" data-category={category} data-code={category === "other" ? code : undefined}>{text}</span>;
}
