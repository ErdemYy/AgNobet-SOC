"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { isTimeRange, type TimeRange } from "@/lib/command-center";

/**
 * Client state shared by the top bar and the page below it (the time range). The range is mirrored into the URL
 * (`?range=`) with `history.replaceState`, so a refresh or a shared link keeps the analyst's view.
 */
interface ShellState { range: TimeRange; setRange: (r: TimeRange) => void }

const ShellContext = createContext<ShellState>({ range: "24h", setRange: () => {} });

export function ShellStateProvider({ children }: { children: ReactNode }) {
  const [range, setRangeState] = useState<TimeRange>("24h");
  useEffect(() => {
    const fromUrl = new URLSearchParams(window.location.search).get("range");
    // Reading the URL once after hydration keeps server and first client render identical.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (isTimeRange(fromUrl)) setRangeState(fromUrl);
  }, []);
  const setRange = useCallback((r: TimeRange) => {
    setRangeState(r);
    const url = new URL(window.location.href);
    if (r === "24h") url.searchParams.delete("range"); else url.searchParams.set("range", r);
    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}${url.hash}`);
  }, []);
  const value = useMemo(() => ({ range, setRange }), [range, setRange]);
  return <ShellContext.Provider value={value}>{children}</ShellContext.Provider>;
}

export const useShellState = () => useContext(ShellContext);
