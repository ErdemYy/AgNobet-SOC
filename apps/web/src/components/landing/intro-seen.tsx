"use client";

import { useEffect } from "react";

/** Marks the intro as seen for this browser session (non-sensitive cookie). */
export function IntroSeen({ name }: { name: string }) {
  useEffect(() => {
    document.cookie = `${name}=1; Path=/; SameSite=Lax`;
  }, [name]);
  return null;
}
