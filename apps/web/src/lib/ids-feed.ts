"use client";

import { useEffect, useRef } from "react";

import type { RequestFn } from "./api";
import { useOpenFeed } from "./live-feed";
import { getIdsStatus, type IdsStatus } from "./live-ids";
import { sharedPoll } from "./shared-poll";

export const CAPTURING: readonly string[] = ["starting", "running", "stopping"];
/** While traffic is measured the numbers move: both pages must agree within two seconds. Otherwise nothing changes. */
export const IDS_ACTIVE_MS = 2_000, IDS_IDLE_MS = 10_000;

let capture = "";
const feed = sharedPoll<IdsStatus>(getIdsStatus,
  (s) => (CAPTURING.includes(capture) || CAPTURING.includes(s?.liveCapture.state ?? "") ? IDS_ACTIVE_MS : IDS_IDLE_MS));

export const refreshIds = feed.refresh;
export const usePassiveIds = feed.usePassive;

/**
 * The detector status, one source for the Command Center and the live page. `session` is the capture state that the
 * live connection reports: when it differs from the state in the last answer, the status is read again at once.
 */
export function useIdsStatus(request: RequestFn, { enabled = true, session }: { enabled?: boolean; session?: string } = {}) {
  const open = useOpenFeed()?.snap?.session.state;
  const now = session ?? open ?? "";
  const poll = feed.usePoll(request, enabled);
  const known = poll.data?.liveCapture.state;
  const last = useRef("");
  useEffect(() => {
    if (!enabled) return;
    capture = now;
    const changed = last.current !== "" && last.current !== now;
    last.current = now;
    if (now && (changed || (known !== undefined && now !== known))) refreshIds();
    // Only a change of the live state asks again; the answer itself must not start a loop.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, now]);
  return poll;
}
