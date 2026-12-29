"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Fold, useCompact } from "@/components/ui/fold";
import { Button, CONTROL, Chip, Notice } from "@/components/ui/primitives";
import { akisLabels } from "@/i18n/akis";
import type { Locale } from "@/i18n/config";
import type { LiveNetworkLabels } from "@/i18n/live-network";
import { apiFailureCode, ignoreBody } from "@/lib/api";
import { ATTESTATIONS, AUTH_DEFAULT_MINUTES, AUTH_MAX_MINUTES, LIVE_BASE, SETTING_ACKNOWLEDGEMENTS, type AdapterRow,
  type Attestation, type AuthorizationBody, type LiveSnapshot } from "@/lib/live-network";
import { plainError } from "@/lib/error-messages";
import { useStop } from "@/lib/stop-session";
import { isRec } from "@/lib/validate";
import { StopButton, StopNotice } from "./stop-control";

const CONSENTS = "/api/v1/windows/live/consents";
const parseToken = (raw: unknown) => isRec(raw) && typeof raw.token === "string" && typeof raw.id === "string"
  ? { id: raw.id, token: raw.token } : null;
const parseAuth = (raw: unknown) => isRec(raw) && typeof raw.id === "string" && raw.state === "active" ? raw : null;
const parseSetting = (raw: unknown) => isRec(raw) && typeof raw.enabled === "boolean" ? raw : null;
const NO_ATTESTATION = Object.fromEntries(ATTESTATIONS.map(a => [a, false])) as Record<Attestation, boolean>;
const NO_ACK = Object.fromEntries(SETTING_ACKNOWLEDGEMENTS.map(a => [a, false])) as Record<string, boolean>;
const DURATIONS = [5, 10, 15, 20, 30].filter(m => m <= AUTH_MAX_MINUTES);
/** Gates the one-click start itself clears (it creates the authorization); any other reason keeps the button off. */
const STARTABLE = new Set(["network_authorization_required", "network_authorization_mismatch"]);

/**
 * Capture Session Controls. Every decision shown here comes from the API (`adapters[].decision`); the buttons only
 * reflect it. Tokens live in memory for one start and are never displayed or stored.
 */
export function SessionControls({ snap, t, locale, onChanged }: { snap: LiveSnapshot | null; t: LiveNetworkLabels; locale: Locale; onChanged: () => void }) {
  const c = t.controls;
  const { request, isAdmin } = useSession();
  const [selected, setSelected] = useState("");
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [minutes, setMinutes] = useState(10);
  const [labScope, setLabScope] = useState<string>(c.labScopeDefault);
  const [auth, setAuth] = useState<Omit<AuthorizationBody, "interface" | "attestations">>(
    { scopeKind: "own_home_network", scope: "", durationMinutes: AUTH_DEFAULT_MINUTES });
  const [attested, setAttested] = useState<Record<Attestation, boolean>>(NO_ATTESTATION);
  const [acks, setAcks] = useState<Record<string, boolean>>(NO_ACK);
  const p = t.physical, a = akisLabels[locale].setup;
  const accepted = snap?.authorization.physicalLive === "ACCEPTED";
  const allAttested = ATTESTATIONS.every(a => attested[a]);

  const running = ["starting", "running", "stopping"].includes(snap?.session.state ?? "");
  const compact = useCompact();
  const stop = useStop("capture", request, snap ? running : null);
  const adapter: AdapterRow | undefined = snap?.adapters.find(a => a.id === selected);
  const decision = adapter?.decision;

  async function run<T>(fn: () => Promise<{ ok: true; data: T } | { ok: false; failure: Parameters<typeof apiFailureCode>[0] }>, then?: (d: T) => void) {
    setWorking(true); setError("");
    try {
      const res = await fn();
      if (res.ok) then?.(res.data);
      else setError(apiFailureCode(res.failure));
    } finally { setWorking(false); onChanged(); }
  }

  /** Lab: consent and start in one click (the consent is created for this start only). */
  async function startLab(id: string) {
    setWorking(true); setError("");
    try {
      const consent = await request(CONSENTS, { method: "POST", parse: parseToken, body: {
        interface: id, purpose: "virtual_lab_portscan", durationMinutes: minutes, condition: null, scope: labScope.trim(), noRawPcap: true } });
      if (!consent.ok) { setError(apiFailureCode(consent.failure)); return; }
      const started = await request(`${LIVE_BASE}/session/start`, { method: "POST", parse: ignoreBody, body: { interface: id, consent: consent.data.token } });
      if (!started.ok) setError(apiFailureCode(started.failure));
    } finally { setWorking(false); onChanged(); }
  }

  /** Physical: the user's one tick authorizes this network for this session, then the session starts. */
  async function startPhysical(id: string) {
    setWorking(true); setError("");
    try {
      const scope = c.scopeKinds[auth.scopeKind]!;
      const authorized = await request(`${LIVE_BASE}/authorizations`, { method: "POST", parse: parseAuth, body: {
        interface: id, scopeKind: auth.scopeKind, scope,
        attestations: Object.fromEntries(ATTESTATIONS.map(a => [a, true])) as AuthorizationBody["attestations"],
        durationMinutes: auth.durationMinutes } });
      if (!authorized.ok) { setError(apiFailureCode(authorized.failure)); return; }
      const consent = await request(CONSENTS, { method: "POST", parse: parseToken, body: {
        interface: id, purpose: "physical_live_monitoring", durationMinutes: Math.min(auth.durationMinutes, AUTH_MAX_MINUTES),
        condition: null, scope, noRawPcap: true } });
      if (!consent.ok) { setError(apiFailureCode(consent.failure)); return; }
      const started = await request(`${LIVE_BASE}/session/start`, { method: "POST", parse: ignoreBody, body: { interface: id, consent: consent.data.token } });
      if (!started.ok) setError(apiFailureCode(started.failure));
      setAttested(NO_ATTESTATION);
    } finally { setWorking(false); onChanged(); }
  }

  if (!isAdmin) return <section className="ak-setup" aria-label={c.title} data-testid="session-controls-readonly">
    <p className="lns-muted">{c.analyst}</p><p className="lns-muted">{c.payload}</p></section>;

  const step = (id: "allow" | "adapter" | "time" | "confirm", n: number, done: boolean, children: ReactNode) =>
    <li className="ak-step" data-done={done || undefined} data-step={id}><h3><span aria-hidden>{n}</span>{a.steps[id]}</h3><div>{children}</div></li>;
  const physical = adapter?.kind === "physical", isolated = adapter?.kind === "isolated_lab";

  return <section className="ak-setup" aria-label={c.title} data-testid="session-controls">
    <p className="lns-muted">{a.lead}</p>
    {(running || stop.phase !== "idle") && <div className="ak-setup-running">
      <StopButton stop={stop} label={c.stop} locale={locale} testId="stop-capture" disabled={!running || working}
        serverStopping={snap?.session.state === "stopping"} onDone={onChanged} />
      {!compact && <StopNotice stop={stop} known={snap !== null} locale={locale} testId="stop-capture-note" />}</div>}

    <ol className="ak-steps">
      {step("allow", 1, accepted, <div data-testid="physical-setting" data-enabled={accepted}>
        <p><Chip tone={accepted ? "success" : "warning"} testId="physical-live-state" data={snap?.authorization.physicalLive ?? "unknown"}>{accepted ? p.settingOn : p.settingOff}</Chip>
          {" "}{accepted ? a.allowOn : a.allowOff}</p>
        <Fold title={a.allowMore} open={!!snap && !accepted}>
          <p className="text-sm">{p.settingWhat}</p>
          <p className="lns-muted text-sm">{p.settingNoCapture}</p>
          {accepted ? <>
            <Button variant="danger" disabled={working} data-testid="physical-disable"
              onClick={() => void run(() => request(`${LIVE_BASE}/settings/physical`, { method: "POST", parse: parseSetting, body: { enabled: false } }),
                () => setAcks(NO_ACK))}>{p.disable}</Button>
            <p className="lns-muted text-sm">{p.disableNote}</p>
          </> : <fieldset className="ak-checks" disabled={working}>
            {SETTING_ACKNOWLEDGEMENTS.map(k => <label key={k}>
              <input type="checkbox" data-testid={`ack-${k}`} checked={acks[k] ?? false} onChange={e => setAcks(s => ({ ...s, [k]: e.target.checked }))} /><span>{p.acks[k]}</span></label>)}
            <Button disabled={working || !SETTING_ACKNOWLEDGEMENTS.every(k => acks[k])} data-testid="physical-enable"
              onClick={() => void run(() => request(`${LIVE_BASE}/settings/physical`, { method: "POST", parse: parseSetting,
                body: { enabled: true, acknowledgements: Object.fromEntries(SETTING_ACKNOWLEDGEMENTS.map(k => [k, true])) } }),
                () => setAcks(NO_ACK))}>{p.enable}</Button>
          </fieldset>}
        </Fold>
        <ActiveAuthorizations snap={snap} t={t} locale={locale} onChanged={onChanged} />
      </div>)}

      {step("adapter", 2, !!adapter, <>
        <p className="text-sm">{a.adapterLead}</p>
        <fieldset disabled={running || working}>
          <legend className="sr-only">{c.adapters}</legend>
          {!snap?.adapters.length ? <p className="lns-muted text-sm" data-testid="no-adapter" data-dependency={snap?.session.dependency ?? ""}>
            {snap?.session.dependency ? plainError(locale, snap.session.dependency, { ...t.errors, other: a.listFailed }) : a.listUnread}</p> :
            snap.adapters.map(x => <label key={x.id} className={`lns-adapter ${selected === x.id ? "is-selected" : ""}`} data-testid={`adapter-${x.kind}`}>
              <input type="radio" name="lns-adapter" value={x.id} checked={selected === x.id} onChange={() => { setSelected(x.id); setAttested(NO_ATTESTATION); setError(""); }} />
              <span className="min-w-0 flex-1"><span className="block font-medium">{x.name}</span>
                <span className="lns-muted text-sm">{[x.kind === "isolated_lab" ? c.lab : c.physical, x.ready ? c.ready : c.notReady,
                  x.network ? `${c.category[x.network.category] ?? t.unknown}${x.network.tag ? ` · ${x.network.tag}` : ""}` : ""].filter(Boolean).join(" · ")}</span></span>
            </label>)}
        </fieldset>
        <Button disabled={running || working} onClick={() => void run(() => request(`${LIVE_BASE}/adapters/refresh`, { method: "POST", body: {}, parse: ignoreBody }))}
          data-testid="refresh-adapters">{snap?.adapters.length ? a.again : a.findAdapters}</Button>
        <p className="lns-muted text-sm">{a.findNote}</p>
        {adapter && decision && <div data-testid="start-gates" data-allowed={decision.allowed}>
          {decision.allowed ? <p className="lns-gate is-pass">✓ {c.allowed}</p> :
            <ul>{decision.reasons.map(r => physical && STARTABLE.has(r)
              // What the last step asks for is not a fault: it is said, but not as a failure.
              ? <li key={r} className="lns-gate" data-reason={r} data-next>→ {a.nextStep}</li>
              : <li key={r} className="lns-gate is-fail" data-reason={r}>✕ {t.reasons[r] ?? t.notAllowed}</li>)}</ul>}
          {physical && decision.reasons.includes("physical_live_not_accepted") && <Notice tone="warning">{c.physicalBlocked}</Notice>}
        </div>}
      </>)}

      {step("time", 3, !!adapter, <>
        {isolated && <label className="block text-sm">{c.labScope}<input className={CONTROL} value={labScope} maxLength={200} onChange={e => setLabScope(e.target.value)} /></label>}
        {isolated ? <label className="block text-sm">{c.minutes}<select className={CONTROL} value={minutes} onChange={e => setMinutes(Number(e.target.value))}>
            {[5, 10, 20, 30].map(m => <option key={m} value={m}>{m}</option>)}</select></label>
          : <label className="block text-sm">{p.authMinutes}<select className={CONTROL} value={auth.durationMinutes} disabled={!physical || running} data-testid="auth-minutes"
              onChange={e => setAuth(s => ({ ...s, durationMinutes: Number(e.target.value) }))}>
              {DURATIONS.map(m => <option key={m} value={m}>{m}</option>)}</select></label>}
        <p className="lns-muted text-sm">{a.timeLead}</p>
      </>)}

      {step("confirm", 4, physical && allAttested, <>
        {isolated && !running && <Button variant="primary" disabled={working || !labScope.trim() || !snap?.authorization.canStart || !adapter.ready || !decision?.allowed} data-testid="start-lab"
          onClick={() => void startLab(adapter.id)}>{c.startLab}</Button>}
        {physical && !running && <div data-testid="physical-authorization">
          {/* One tick by the user covers the six statements, all shown; the server still records each of them. */}
          <label className="ak-attest" data-testid="attestations">
            <input type="checkbox" data-testid="attest-all" checked={allAttested}
              onChange={e => setAttested(Object.fromEntries(ATTESTATIONS.map(k => [k, e.target.checked])) as Record<Attestation, boolean>)} />
            <span><span className="block font-medium">{p.attestAll}</span>
              <ul>{ATTESTATIONS.map(k => <li key={k}>{p.attestations[k]}</li>)}</ul></span>
          </label>
          <Button variant="primary" disabled={working || !allAttested || !snap?.authorization.canStart || !accepted || !adapter.ready
            || snap.authorization.npcap !== "PASS" || !decision || decision.kind !== "physical"
            || (!decision.allowed && !decision.reasons.length) || decision.reasons.some(r => !STARTABLE.has(r))}
            data-testid="start-physical" onClick={() => void startPhysical(adapter.id)}>{c.startPhysical}</Button>
        </div>}
        <p className="lns-muted text-sm">{p.startNote} {c.payload}</p>
      </>)}
    </ol>

    {error && <Notice tone="warning"><span data-testid="control-error" data-code={error}>{plainError(locale, error, t.errors)}</span></Notice>}
    <p className="text-sm"><Link className="cc-link" href="/live/lab">{a.testLink}</Link></p>
  </section>;
}

/** The permissions that are in force, each with its way back. Revoking one ends the session that uses it. */
function ActiveAuthorizations({ snap, t, locale, onChanged }: { snap: LiveSnapshot | null; t: LiveNetworkLabels; locale: Locale; onChanged: () => void }) {
  const { request } = useSession();
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const rows = snap?.authorization.authorizations ?? [], p = t.physical;
  async function revoke(id: string) {
    setWorking(true); setError("");
    const res = await request(`${LIVE_BASE}/authorizations/${encodeURIComponent(id)}/revoke`, { method: "POST", body: {}, parse: ignoreBody });
    if (!res.ok) setError(apiFailureCode(res.failure));
    setWorking(false); onChanged();
  }
  if (!rows.length) return null;
  return <div data-testid="active-authorizations">
    <p className="text-sm">{p.activeAuths}</p>
    <ul>{rows.map(x => <li key={x.id} className="flex flex-wrap items-center gap-2 text-sm" data-testid="authorization-row">
      <span>{t.controls.category[x.networkCategory] ?? t.unknown} · {x.networkTag}</span>
      <span className="lns-muted">{x.used ? p.used : p.unused} · {p.expires} <time dateTime={x.expiresAt}>{new Date(x.expiresAt).toLocaleTimeString(locale)}</time></span>
      <Button variant="danger" disabled={working} data-testid="revoke-authorization" onClick={() => void revoke(x.id)}>{p.revoke}</Button></li>)}</ul>
    {error && <Notice tone="warning"><span data-testid="revoke-error" data-code={error}>{plainError(locale, error, t.errors)}</span></Notice>}
  </div>;
}

/** Beside a running session on the real network: what was allowed, and the two ways to take it back. */
export function SessionPermission({ snap, t, locale, onChanged }: { snap: LiveSnapshot; t: LiveNetworkLabels; locale: Locale; onChanged: () => void }) {
  const { request, isAdmin } = useSession();
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const p = t.physical, live = snap.session.captureSource === "live" && ["starting", "running", "stopping"].includes(snap.session.state);
  if (!isAdmin || (!live && !snap.authorization.authorizations?.length)) return null;
  async function off() {
    setWorking(true); setError("");
    const res = await request(`${LIVE_BASE}/settings/physical`, { method: "POST", parse: parseSetting, body: { enabled: false } });
    if (!res.ok) setError(apiFailureCode(res.failure));
    setWorking(false); onChanged();
  }
  return <Fold title={akisLabels[locale].setup.permission} testId="session-permission" open className="ak-permission">
    <ActiveAuthorizations snap={snap} t={t} locale={locale} onChanged={onChanged} />
    {snap.authorization.physicalLive === "ACCEPTED" && <><Button variant="danger" disabled={working} data-testid="physical-disable" onClick={() => void off()}>{p.disable}</Button>
      <p className="ak-fine">{p.disableNote}</p></>}
    {error && <Notice tone="warning"><span data-testid="permission-error" data-code={error}>{plainError(locale, error, t.errors)}</span></Notice>}
  </Fold>;
}
