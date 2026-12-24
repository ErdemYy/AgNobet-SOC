"use client";
import { useSyncExternalStore } from "react";

import type { Locale } from "@/i18n/config";
import { tabletLabels } from "@/i18n/tablet";
import { isTabletAddress } from "@/lib/tablet";

import { Icon } from "./icons";

const never = () => () => {};

/** Says on every page of a paired tablet that the bridge only shows; the PC refuses actions sent from there. */
export function TabletNotice({ locale }: { locale: Locale }) {
  const tablet = useSyncExternalStore(never, () => isTabletAddress(window.location), () => false);
  if (!tablet) return null;
  const t = tabletLabels[locale];
  return (
    <div role="note" className="cc-banner cc-tablet-note" data-testid="tablet-notice">
      <Icon name="tablet" />
      <div><strong>{t.noticeTitle}</strong><p>{t.noticeBody}</p></div>
    </div>
  );
}
