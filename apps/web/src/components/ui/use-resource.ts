"use client";
import { useEffect, useState } from "react";

export type Resource<T> = {status: "loading"} | {status: "ready"; data: T} | {status: "error"};
/** Callers memoize load. Keyed state prevents old data flashing after a retry. */
export function useResource<T>(load: (signal: AbortSignal) => Promise<{ok: true; data: T} | {ok: false; failure: unknown}>, revision: number): Resource<T> {
  const [state, setState] = useState<{load: typeof load; revision: number; result: Resource<T>} | null>(null);
  useEffect(() => {
    const ctrl = new AbortController();
    void load(ctrl.signal).then(r => {
      if (!ctrl.signal.aborted) setState({load, revision, result: r.ok ? {status: "ready", data: r.data} : {status: "error"}});
    });
    return () => ctrl.abort();
  }, [load, revision]);
  return state?.load === load && state.revision === revision ? state.result : {status: "loading"};
}
