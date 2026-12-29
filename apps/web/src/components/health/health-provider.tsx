"use client";

import { createContext, use, useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import { INITIAL_HEALTH, probeBackend, type BackendHealth } from "@/lib/health";
import { setResourceState } from "@/lib/resource-state";

const POLL_MS = 15_000;

interface HealthContextValue {
  health: BackendHealth;
  refresh: () => void;
}

const HealthContext = createContext<HealthContextValue | null>(null);

/** Polls the API readiness endpoint and shares the result with all consumers. */
/** `apiUrl` defaults to "" = same-origin (the BFF rewrite forwards `/health/*` to the API). */
export function HealthProvider({ apiUrl = "", children }: { apiUrl?: string; children: ReactNode }) {
  const [health, setHealth] = useState<BackendHealth>(INITIAL_HEALTH);
  const controller = useRef<AbortController | null>(null);

  const refresh = useCallback(() => {
    controller.current?.abort();
    const ctrl = new AbortController();
    controller.current = ctrl;
    // State changes only when a real probe result arrives (initial state is "checking").
    void probeBackend(apiUrl, { signal: ctrl.signal }).then((result) => {
      if (ctrl.signal.aborted) return;
      setHealth(result);
      if (result.api === "up") setResourceState(result.resources); // an answer that is missing says nothing about memory
    });
  }, [apiUrl]);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") refresh();
    }, POLL_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") refresh();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
      controller.current?.abort();
    };
  }, [refresh]);

  return <HealthContext value={{ health, refresh }}>{children}</HealthContext>;
}

export function useHealth(): HealthContextValue {
  const ctx = use(HealthContext);
  if (!ctx) throw new Error("useHealth must be used inside <HealthProvider>");
  return ctx;
}
