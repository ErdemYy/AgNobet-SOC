"use client";

import {
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type ComponentProps,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";
import { createPortal } from "react-dom";
import { useModalEnvironment } from "./use-modal-environment";

/* ------------------------------------------------------------------ Spinner */

export function Spinner({ className = "size-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={`${className} animate-spin motion-reduce:animate-none`} fill="none" aria-hidden>
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

/* ------------------------------------------------------------------- Button */

type Variant = "primary" | "secondary" | "danger";

const VARIANTS: Record<Variant, string> = {
  primary:
    "rounded-full bg-fg px-5 py-2.5 text-sm font-medium text-bg transition-transform hover:-translate-y-0.5 disabled:translate-y-0",
  secondary:
    "rounded-md border border-line-strong px-3 py-1.5 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary",
  danger:
    "rounded-md border border-danger/50 px-3 py-1.5 font-mono text-xs tracking-wide text-danger uppercase transition-colors hover:bg-danger/10",
};

export function Button({
  variant = "secondary",
  loading = false,
  className = "",
  children,
  disabled,
  type = "button",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean }) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`inline-flex items-center justify-center gap-2 disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${className}`}
      {...rest}
    >
      {loading && <Spinner className="size-3.5" />}
      {children}
    </button>
  );
}

/* ------------------------------------------------------------------- Fields */

export const CONTROL =
  "w-full min-w-0 rounded-md border border-line bg-surface px-3 py-2.5 text-sm text-fg transition-colors placeholder:text-muted/60 hover:border-line-strong focus-visible:border-primary aria-[invalid=true]:border-danger [color-scheme:dark]";

export function FieldShell({
  id,
  label,
  hint,
  error,
  optionalLabel,
  children,
}: {
  id: string;
  label: string;
  hint?: string | undefined;
  error?: string | null | undefined;
  optionalLabel?: string | undefined;
  children: ReactNode;
}) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1.5 flex flex-wrap items-baseline gap-x-2 text-sm text-fg">
        <span>{label}</span>
        {optionalLabel && <span className="font-mono text-[10px] tracking-wider text-muted uppercase">{optionalLabel}</span>}
      </label>
      {children}
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-1.5 text-xs leading-relaxed text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="mt-1.5 text-xs leading-relaxed text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

type TextFieldProps = Omit<ComponentProps<"input">, "id"> & {
  label: string;
  hint?: string | undefined;
  error?: string | null | undefined;
  optionalLabel?: string | undefined;
};

export function TextField({ label, hint, error, optionalLabel, className = "", ...rest }: TextFieldProps) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} hint={hint} error={error} optionalLabel={optionalLabel}>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
        className={`${CONTROL} ${className}`}
        {...rest}
      />
    </FieldShell>
  );
}

type SelectFieldProps = Omit<SelectHTMLAttributes<HTMLSelectElement>, "id"> & {
  label: string;
  hint?: string | undefined;
  options: readonly { value: string; label: string }[];
};

export function SelectField({ label, hint, options, className = "", ...rest }: SelectFieldProps) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} hint={hint}>
      <select id={id} aria-describedby={hint ? `${id}-hint` : undefined} className={`${CONTROL} ${className}`} {...rest}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </FieldShell>
  );
}

export function CheckboxField({
  label,
  checked,
  onChange,
  disabled,
  testId,
}: {
  label: string;
  checked: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
  testId?: string;
}) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2.5 text-sm text-fg has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-60">
      <input
        type="checkbox"
        data-testid={testId}
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
        className="size-4 accent-[var(--color-primary)]"
      />
      {label}
    </label>
  );
}

export function PasswordField({
  label,
  showLabel,
  hideLabel,
  hint,
  error,
  className = "",
  ...rest
}: Omit<ComponentProps<"input">, "id" | "type"> & {
  label: string;
  showLabel: string;
  hideLabel: string;
  hint?: string | undefined;
  error?: string | null | undefined;
}) {
  const id = useId();
  const [visible, setVisible] = useState(false);
  return (
    <FieldShell id={id} label={label} hint={hint} error={error}>
      <div className="relative">
        <input
          id={id}
          type={visible ? "text" : "password"}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
          spellCheck={false}
          autoCapitalize="none"
          autoCorrect="off"
          className={`${CONTROL} pr-11 ${className}`}
          {...rest}
        />
        <button
          type="button"
          aria-pressed={visible}
          aria-label={visible ? hideLabel : showLabel}
          title={visible ? hideLabel : showLabel}
          onClick={() => setVisible((v) => !v)}
          className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-md text-muted transition-colors hover:text-fg"
        >
          <svg viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" />
            <circle cx="12" cy="12" r="3" />
            {visible && <path d="M4 4l16 16" />}
          </svg>
        </button>
      </div>
    </FieldShell>
  );
}

/* ------------------------------------------------------------------- Notice */

type Tone = "info" | "success" | "danger" | "warning";

const TONES: Record<Tone, string> = {
  info: "border-line-strong bg-surface text-fg",
  success: "border-success/40 bg-success/10 text-success",
  danger: "border-danger/40 bg-danger/10 text-danger",
  warning: "border-warning/40 bg-warning/10 text-warning",
};

export function Notice({
  tone = "info",
  children,
  testId,
  live = true,
}: {
  tone?: Tone;
  children: ReactNode;
  testId?: string;
  live?: boolean;
}) {
  return (
    <div
      data-testid={testId}
      data-tone={tone}
      role={live ? (tone === "danger" || tone === "warning" ? "alert" : "status") : undefined}
      className={`rounded-md border px-3.5 py-2.5 text-sm leading-relaxed ${TONES[tone]}`}
    >
      {children}
    </div>
  );
}

/* ------------------------------------------------------------------- Dialog */

const FOCUSABLE =
  'a[href], button:not([disabled]), summary, input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Modal dialog. Mount it only while open (mount == open): focus moves inside,
 * Tab is trapped, Esc closes and focus returns to the opener.
 */
export function Dialog({
  title,
  onClose,
  children,
  testId = "dialog",
  closeOnBackdrop = true,
  size = "compact",
  closeLabel,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  testId?: string;
  closeOnBackdrop?: boolean;
  size?: "compact" | "wide";
  closeLabel?: string;
}) {
  useModalEnvironment();
  const panelRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  const titleId = useId();

  useEffect(() => {
    onCloseRef.current = onClose;
  });

  useEffect(() => {
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const first = panelRef.current?.querySelector<HTMLElement>("[data-autofocus], input, select, textarea") ?? panelRef.current?.querySelector<HTMLElement>(FOCUSABLE);
    first?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onCloseRef.current();
        return;
      }
      if (e.key !== "Tab" || !panelRef.current) return;
      const nodes = Array.from(panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
      if (nodes.length === 0) return;
      const head = nodes[0]!;
      const tail = nodes[nodes.length - 1]!;
      const active = document.activeElement;
      if (!panelRef.current.contains(active)) {
        e.preventDefault();
        head.focus();
      } else if (e.shiftKey && active === head) {
        e.preventDefault();
        tail.focus();
      } else if (!e.shiftKey && active === tail) {
        e.preventDefault();
        head.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      if (opener?.isConnected) opener.focus();
    };
  }, []);

  return createPortal(
    <div className="soc-overlay fixed inset-0 z-[70] flex items-end justify-center p-0 sm:items-center sm:p-6">
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={closeOnBackdrop ? onClose : undefined} aria-hidden />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        data-testid={testId}
        className={`relative max-h-dvh w-full rounded-t-2xl border border-line-strong bg-bg shadow-2xl sm:rounded-2xl ${closeLabel ? "soc-detail-dialog flex flex-col overflow-hidden" : "overflow-y-auto p-5 sm:p-6"} ${size === "wide" ? "sm:max-w-3xl" : "sm:max-w-md"}`}
      >
        <div className={closeLabel ? "soc-dialog-heading" : undefined}><h2 id={titleId} className="font-display text-xl font-semibold text-fg">
          {title}
        </h2>
        {closeLabel && <button type="button" onClick={onClose} className="soc-dialog-close">{closeLabel} <span aria-hidden>×</span></button>}</div>
        <div className={closeLabel ? "soc-dialog-body" : "mt-3"}>{children}</div>
      </div>
    </div>,
    document.body,
  );
}

/* --------------------------------------------------------------- StatusChip */

export function Chip({ tone, children, testId, data }: { tone: "success" | "warning" | "danger" | "muted" | "primary"; children: ReactNode; testId?: string; data?: string }) {
  const tones = {
    success: "border-success/40 bg-success/10 text-success",
    warning: "border-warning/40 bg-warning/10 text-warning",
    danger: "border-danger/40 bg-danger/10 text-danger",
    primary: "border-primary/40 bg-primary/10 text-primary",
    muted: "border-line-strong bg-surface text-muted",
  } as const;
  return (
    <span
      data-testid={testId}
      data-value={data}
      className={`inline-flex max-w-full items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[11px] tracking-wide ${tones[tone]}`}
    >
      <span className="size-1.5 shrink-0 rounded-full bg-current" aria-hidden />
      <span className="min-w-0 break-words">{children}</span>
    </span>
  );
}
