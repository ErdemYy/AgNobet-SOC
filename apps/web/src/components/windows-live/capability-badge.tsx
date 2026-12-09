import { Chip } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { isRec } from "@/lib/validate";

const labels = {
  verified_live: ["Doğrulanmış canlı tespit", "Verified live detection"],
  live_research_shadow: ["Canlı araştırma · Gölge mod", "Live research · Shadow mode"],
  lab_research_shadow: ["Sanal lab araştırması · Gölge mod · Fiziksel değil", "Virtual lab research · Shadow mode · Not physical"],
  offline_verified: ["Çevrimdışı doğrulanmış bulgu", "Verified offline finding"],
  offline_research: ["Çevrimdışı araştırma", "Offline research"],
  ids_signature: ["IDS imzası", "IDS signature"],
  demo: ["Demo · Sentetik örnek", "Demo · Synthetic example"],
  unknown: ["Yetersiz kanıt", "Insufficient evidence"],
} as const;

export function CapabilityBadge({ value, locale }: {value: unknown; locale: Locale}) {
  if (typeof value !== "string" || !Object.hasOwn(labels, value)) return null;
  const capability = value as keyof typeof labels;
  return <span data-testid="soc-capability" data-capability={capability}>
    <Chip tone={capability === "verified_live" || capability === "offline_verified" ? "success" : "muted"}>
      {labels[capability][locale === "tr" ? 0 : 1]}
    </Chip>
  </span>;
}

export function eventCapability(socEvent: unknown) {
  return isRec(socEvent) ? socEvent.capabilityStatus : undefined;
}
