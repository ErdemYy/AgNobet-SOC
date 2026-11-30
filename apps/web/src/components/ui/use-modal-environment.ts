"use client";
import { useEffect, useRef, useSyncExternalStore, type RefObject } from "react";

const subscribe = () => () => {};
const browserBody = () => document.body;
const serverBody = () => null;
const TABBABLE = 'a[href], button, summary, input:not([type=hidden]), select, textarea, [tabindex]';

export function usePortalBody() {
  return useSyncExternalStore(subscribe, browserBody, serverBody);
}

function tabbable(panel: HTMLElement) {
  return Array.from(panel.querySelectorAll<HTMLElement>(TABBABLE)).filter(node => {
    if (node.tabIndex < 0 || node.matches(":disabled") || node.closest("[hidden], [inert], [aria-hidden=true]")) return false;
    const disclosure = node.closest("details:not([open])");
    if (disclosure && !disclosure.querySelector(":scope > summary")?.contains(node)) return false;
    return node.checkVisibility?.({ visibilityProperty: true }) ?? true;
  });
}

/** Keep workspace isolation, scroll and focus on the same mount/unmount lifecycle. */
export function useModalEnvironment(panelRef: RefObject<HTMLElement | null>, onClose: () => void) {
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; }, [onClose]);
  useEffect(() => {
    const panel = panelRef.current;
    if (!panel) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const app = document.querySelector<HTMLElement>(".soc-app");
    const previousInert = app?.inert ?? false;
    const previousOverflow = document.body.style.overflow;
    if (app) app.inert = true;
    document.body.style.overflow = "hidden";
    const nodes = tabbable(panel);
    const preferred = nodes.find(node => node.matches("[data-autofocus]")) ??
      nodes.find(node => node.matches("input, select, textarea")) ?? nodes[0] ?? panel;
    preferred.focus();

    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented) return;
      if (event.key === "Escape") {
        event.preventDefault();
        close.current();
      }
      if (event.key !== "Tab") return;
      const items = tabbable(panel);
      const first = items[0] ?? panel;
      const last = items.at(-1) ?? panel;
      const active = document.activeElement;
      if (!panel.contains(active) || active === panel || (event.shiftKey ? active === first : active === last)) {
        event.preventDefault();
        (event.shiftKey ? last : first).focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      if (app) app.inert = previousInert;
      document.body.style.overflow = previousOverflow;
      if (opener?.isConnected) opener.focus({ preventScroll: true });
    };
  }, [panelRef]);
}
