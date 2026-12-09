import { CopyValue } from "@/components/ui/soc";
import type { Locale } from "@/i18n/config";
import { ddosShadowLabels } from "@/i18n/ddos-shadow";

export function EvidenceReferences({ fields, locale }: {
  fields: { label: string; value: string | null | undefined }[];
  locale: Locale;
}) {
  const t = ddosShadowLabels[locale];
  if (!fields.some(field => field.value)) return null;
  return <details className="min-w-0" data-testid="evidence-references">
    <summary className="cursor-pointer rounded-sm py-1 text-xs text-primary focus-visible:outline focus-visible:outline-primary">
      {t.references}
    </summary>
    <dl className="mt-2 space-y-2 border-l border-line pl-2">
      {fields.map(({ label, value }) => value && <div className="min-w-0" key={label}>
        <dt className="text-xs text-muted">{label}</dt>
        <dd><CopyValue value={value} labels={{ copy: t.copy(label), copied: t.copied, copyFailed: t.copyFailed }} /></dd>
      </div>)}
    </dl>
  </details>;
}
