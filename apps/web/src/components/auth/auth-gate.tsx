"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { DEFAULT_AFTER_LOGIN } from "@/lib/safe-redirect";

import { useSession } from "./session-provider";
import { SessionExpired, type AuthStateLabels } from "./states";

/**
 * Wraps a module's content: when any API call reports that the session ended,
 * the module is replaced by the "session expired" state (nothing stale stays
 * on screen) with a link back to the login page for the current path.
 */
export function AuthGate({ labels, children }: { labels: AuthStateLabels; children: ReactNode }) {
  const { state } = useSession();
  const pathname = usePathname();
  // Only ever reached in the browser: the filters of the page come back after the new sign-in.
  if (state.status === "expired") return <SessionExpired labels={labels} next={pathname ? `${pathname}${window.location.search}` : DEFAULT_AFTER_LOGIN} />;
  return <>{children}</>;
}
