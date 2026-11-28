"use client";
import { useEffect, useState } from "react";

export type Resource<T> = {status: "loading"} | {status: "ready"; data: T; refreshing?: boolean} | {status: "error"};
/** Callers memoize load. Keyed state prevents old data flashing after a retry. */
export function useResource<T>(load: (signal: AbortSignal) => Promise<{ok: true; data: T} | {ok: false; failure: unknown}>, revision: number, keepOnRefresh = false): Resource<T> {
  const [state, setState] = useState<{load: typeof load; revision: number; result: Resource<T>} | null>(null);
  useEffect(() => {
    const ctrl = new AbortController();
    void load(ctrl.signal).then(r => {
      if (!ctrl.signal.aborted) setState({load, revision, result: r.ok ? {status: "ready", data: r.data} : {status: "error"}});
    });
    return () => ctrl.abort();
  }, [load, revision]);
  if (state?.load !== load) return {status: "loading"};
  if (state.revision === revision) return state.result;
  return keepOnRefresh && state.result.status === "ready" ? {...state.result, refreshing: true} : {status: "loading"};
}
