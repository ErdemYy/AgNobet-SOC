"use client";

import { useEffect, useState } from "react";

import type { ApiFailure, ApiResult } from "@/lib/api";

/**
 * One API resource with the five states the Command Center designs for: loading, ready, empty is decided by the
 * caller from `data`, error (network/5xx/malformed), restricted (403) and absent (404: the deployment has no such
 * API). A 401 is already turned into the "session expired" screen by the session provider.
 */
export type ApiState<T> =
  | { status: "loading" }
  | { status: "ready"; data: T; refreshing: boolean }
  | { status: "error" }
  | { status: "restricted" }
  | { status: "absent" };

export function classify(failure: ApiFailure): "error" | "restricted" | "absent" {
  if (failure.kind !== "api") return "error";
  if (failure.status === 403 && failure.code !== "csrf_origin" && failure.code !== "csrf_failed") return "restricted";
  if (failure.status === 404) return "absent";
  return "error";
}

const UNREADABLE = { status: "error" } as const;

/**
 * `load` must be memoised; `revision` re-runs it and keeps the previous data on screen while refreshing. While `lost`
 * (the server is known to be gone) an earlier answer is no longer known to be true and is reported as an error.
 */
export function useApi<T>(load: ((signal: AbortSignal) => Promise<ApiResult<T>>) | null, revision: number, lost = false): ApiState<T> {
  const [state, setState] = useState<{ load: typeof load; revision: number; value: ApiState<T> } | null>(null);
  useEffect(() => {
    if (!load) return;
    const ctrl = new AbortController();
    void load(ctrl.signal).then(r => {
      if (ctrl.signal.aborted) return;
      setState({ load, revision, value: r.ok ? { status: "ready", data: r.data, refreshing: false } : { status: classify(r.failure) } });
    });
    return () => ctrl.abort();
  }, [load, revision]);
  if (!load) return { status: "absent" };
  if (lost) return UNREADABLE;
  if (!state || state.load !== load) return { status: "loading" };
  if (state.revision === revision) return state.value;
  return state.value.status === "ready" ? { ...state.value, refreshing: true } : { status: "loading" };
}
