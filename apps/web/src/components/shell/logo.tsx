/** The sign alone. `id` keeps the gradients of two signs on one page apart. */
export function LogoMark({ className, id = "agn-mark" }: { className?: string; id?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--color-cyan)" />
          <stop offset="1" stopColor="var(--color-violet)" />
        </linearGradient>
      </defs>
      <ellipse cx="16" cy="16" rx="13" ry="6.5" fill="none" stroke={`url(#${id})`} strokeWidth="1.6" transform="rotate(-28 16 16)" />
      <circle cx="16" cy="16" r="4.2" fill="var(--color-fg)" />
      <circle cx="26.2" cy="10.4" r="1.9" fill="var(--color-primary)" />
    </svg>
  );
}

/** Original AğNöbet wordmark: an orbit ring around a sentinel node. */
export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <LogoMark className="size-7" id="agn-logo" />
      <span className="font-display text-[17px] font-semibold tracking-tight text-fg">
        Ağ<span className="text-primary">Nöbet</span>
      </span>
    </span>
  );
}
