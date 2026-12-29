"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useRef, useState } from "react";

import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries/tr";

import { LanguageSwitcher } from "../shell/language-switcher";
import { DEFAULT_AFTER_LOGIN } from "@/lib/safe-redirect";
import { ArrowIcon, BrandMark, Wordmark } from "./brand";

type NavLabels = Dictionary["landing"]["nav"];

export const NAV_TARGETS = [
  { id: "platform", key: "platform" },
  { id: "tespit", key: "technologies" },
  { id: "kanit", key: "howItWorks" },
  { id: "guven", key: "security" },
  { id: "baslangic", key: "docs" },
] as const;

export function LandingHeader({
  labels,
  language,
  locale,
  signedIn,
}: {
  labels: NavLabels;
  language: { label: string } & Record<Locale, string>;
  locale: Locale;
  signedIn: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const menuId = useId();
  const toggleRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  // Active section: the nav target whose section contains the reading band (35-40 % from the top).
  useEffect(() => {
    const els = NAV_TARGETS.map((t) => document.getElementById(t.id)).filter(
      (e): e is HTMLElement => e !== null,
    );
    if (!("IntersectionObserver" in window) || els.length === 0) return;
    const inBand = new Set<string>();
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) inBand.add(e.target.id);
          else inBand.delete(e.target.id);
        }
        setActive(NAV_TARGETS.find((t) => inBand.has(t.id))?.id ?? null);
      },
      { rootMargin: "-35% 0px -60% 0px" },
    );
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, []);

  const close = useCallback((restoreFocus = true) => {
    setOpen(false);
    if (restoreFocus) toggleRef.current?.focus();
  }, []);

  // Mobile menu: scroll lock, focus into the dialog, Escape, focus trap.
  useEffect(() => {
    if (!open) return;
    const html = document.documentElement;
    const previous = html.style.overflow;
    html.style.overflow = "hidden";
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close();
        return;
      }
      if (e.key !== "Tab" || !panelRef.current) return;
      const focusables = panelRef.current.querySelectorAll<HTMLElement>(
        "a[href], button:not([disabled])",
      );
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (!first || !last) return;
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      html.style.overflow = previous;
    };
  }, [open, close]);

  // Close the overlay if the viewport grows past the mobile breakpoint.
  useEffect(() => {
    if (!open || typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(min-width: 1024px)");
    const onChange = () => mq.matches && setOpen(false);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [open]);

  const cta = signedIn
    ? {
        href: DEFAULT_AFTER_LOGIN,
        label: labels.dashboard,
        testId: "landing-dashboard",
      }
    : { href: "/login", label: labels.signIn, testId: "landing-signin" };

  return (
    <>
      <header
        className="lp-header fixed inset-x-0 top-0 z-50"
        data-testid="landing-header"
      >
        <div className="lp-container flex h-[72px] items-center justify-between gap-6 lg:h-20">
          <Link
            href="/"
            className="lp-focus flex items-center gap-3 rounded-sm"
            aria-label="AğNöbet"
          >
            <BrandMark className="size-8" gradientId="agn-hdr" />
            <Wordmark className="text-[19px]" />
          </Link>

          <nav aria-label={labels.label} className="hidden lg:block">
            <ul className="flex items-center gap-8">
              {NAV_TARGETS.map((t) => (
                <li key={t.id}>
                  <a
                    href={`#${t.id}`}
                    aria-current={active === t.id ? "location" : undefined}
                    data-testid={`landing-nav-${t.id}`}
                    className="lp-focus relative rounded-sm py-2 text-[14px] text-fg/70 transition-colors hover:text-fg-strong aria-[current=location]:text-fg-strong"
                  >
                    {labels[t.key]}
                    <span
                      aria-hidden
                      className={`absolute inset-x-0 -bottom-0.5 h-px origin-left bg-cyan transition-transform duration-500 ${active === t.id ? "scale-x-100" : "scale-x-0"}`}
                    />
                  </a>
                </li>
              ))}
            </ul>
          </nav>

          <div className="hidden items-center gap-4 lg:flex">
            <LanguageSwitcher current={locale} labels={language} />
            <Link
              href={cta.href}
              data-testid={cta.testId}
              className="lp-btn lp-btn-primary !py-1 !pl-4 text-sm"
            >
              {cta.label}
              <span className="lp-btn-arrow !size-8">
                <ArrowIcon className="size-3.5" />
              </span>
            </Link>
          </div>

          <button
            ref={toggleRef}
            type="button"
            className="lp-focus -mr-2 grid size-11 place-items-center rounded-full lg:hidden"
            aria-label={labels.openMenu}
            aria-expanded={open}
            aria-controls={menuId}
            onClick={() => setOpen(true)}
          >
            <svg
              viewBox="0 0 24 24"
              className="size-6"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              aria-hidden
            >
              <path d="M3 7h18M3 12h18M3 17h18" />
            </svg>
          </button>
        </div>
      </header>
      {open && (
        <div
          ref={panelRef}
          id={menuId}
          role="dialog"
          aria-modal="true"
          aria-label={labels.menuTitle}
          className="fixed inset-0 z-50 flex flex-col overflow-y-auto bg-black lg:hidden"
          data-testid="landing-menu"
        >
          <div className="lp-container flex h-[72px] shrink-0 items-center justify-between">
            <Link
              href="/"
              className="lp-focus flex items-center gap-3 rounded-sm"
              onClick={() => close(false)}
              aria-label="AğNöbet"
            >
              <BrandMark className="size-8" gradientId="agn-menu" />
              <Wordmark className="text-[19px]" />
            </Link>
            <button
              ref={closeRef}
              type="button"
              className="lp-focus -mr-2 grid size-11 place-items-center rounded-full"
              aria-label={labels.closeMenu}
              onClick={() => close()}
            >
              <svg
                viewBox="0 0 24 24"
                className="size-6"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                aria-hidden
              >
                <path d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
          </div>
          <nav
            aria-label={labels.label}
            className="lp-container flex flex-1 flex-col pt-6 pb-10"
          >
            <ul className="flex flex-col">
              {NAV_TARGETS.map((t, i) => (
                <li
                  key={t.id}
                  className="lp-rise"
                  style={{ animationDelay: `${60 + i * 50}ms` }}
                >
                  <a
                    href={`#${t.id}`}
                    onClick={() => close(false)}
                    className="lp-focus flex min-h-14 items-center justify-between rounded-sm font-display text-[30px] leading-tight text-fg-strong"
                  >
                    {labels[t.key]}
                    <ArrowIcon className="size-5 -rotate-45 text-muted" />
                  </a>
                </li>
              ))}
            </ul>
            <div className="mt-8 border-t border-line pt-8">
              <Link
                href={cta.href}
                onClick={() => close(false)}
                className="lp-focus inline-flex min-h-12 items-center gap-3 rounded-sm font-display text-[28px] text-fg-strong"
              >
                {cta.label}
                <ArrowIcon className="size-5 -rotate-45" />
              </Link>
            </div>
            <div className="mt-auto pt-10">
              <LanguageSwitcher current={locale} labels={language} />
            </div>
          </nav>
        </div>
      )}
    </>
  );
}
