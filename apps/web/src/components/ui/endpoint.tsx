import { endpointParts, LOCAL_ROLE } from "@/lib/command-center";

/** Code and role on their own lines: neither is ever cut. */
export function Endpoint({ tag, port = null, locale }: { tag: string; port?: number | null; locale: string }) {
  const { code, role, family } = endpointParts(tag);
  const lang = locale === "en" ? "en" : "tr";
  const own = role === "local" ? LOCAL_ROLE[lang] : null;
  const end = port === null ? "" : `:${port}`;
  return <span className="ep" title={tag}>
    <span className="ep-code">{code ?? own ?? `${lang === "en" ? "Other end" : "Karşı uç"}${family ? ` ${family}` : ""}`}{end}</span>
    {code && own && <span className="ep-role">{own}</span>}</span>;
}
