"use client";
import { useEffect } from "react";

/** Portal modals isolate the authenticated workspace and preserve its scroll position. */
export function useModalEnvironment() {
  useEffect(() => {
    const app = document.querySelector<HTMLElement>(".soc-app");
    const previousInert = app?.inert ?? false;
    const previousOverflow = document.body.style.overflow;
    if (app) app.inert = true;
    document.body.style.overflow = "hidden";
    return () => {
      if (app) app.inert = previousInert;
      document.body.style.overflow = previousOverflow;
    };
  }, []);
}
