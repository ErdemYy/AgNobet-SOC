"use client";

import { useEffect, useState } from "react";

import type { RequestFn } from "./api";
import { usePassiveIds } from "./ids-feed";
import { getIdsStatus, type IdsStatus } from "./live-ids";
import { useOpenFeed } from "./live-feed";

const openIn = (s: IdsStatus) => s.counts.live.open + s.counts.lab_live.open;

/**
 * Open alerts for the mark on "Threats"; null when it is not known. A page that already follows the detector status
 * decides it. Elsewhere it is read once, and again when a session begins or ends: the shell adds no loop of its own.
 */
export function useAlarmCount(request: RequestFn, enabled: boolean): number | null {
  const shared = usePassiveIds();
  const session = useOpenFeed()?.snap?.session.state;
  const [read, setRead] = useState<number | null>(null);
  const known = shared.data !== null;
  useEffect(() => {
    if (!enabled || known) return;
    const ctrl = new AbortController();
    void getIdsStatus(request, ctrl.signal).then(r => { if (!ctrl.signal.aborted) setRead(r.ok ? openIn(r.data) : null); });
    return () => ctrl.abort();
  }, [request, enabled, known, session]);
  if (!enabled || shared.failed) return null;
  return shared.data ? openIn(shared.data) : read;
}
