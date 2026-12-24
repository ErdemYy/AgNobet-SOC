"use client";

import { useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Fold, useCompact } from "@/components/ui/fold";
import { Button, CONTROL, Chip, Notice } from "@/components/ui/primitives";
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
  const p = t.physical;
  const accepted = snap?.authorization.physicalLive === "ACCEPTED";
  const allAttested = ATTESTATIONS.every(a => attested[a]);
  const activeAuths = snap?.authorization.authorizations ?? [];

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

  if (!isAdmin) return <section className="lns-panel" aria-labelledby="lns-controls"><h2 id="lns-controls" className="lns-h2">{c.title}</h2>
    <p className="lns-muted">{c.analyst}</p><p className="lns-muted">{c.payload}</p></section>;

  return <section className="lns-panel space-y-4" aria-labelledby="lns-controls" data-testid="session-controls">
    <div className="lns-panel-head"><h2 id="lns-controls" className="lns-h2">{c.title}</h2>
      <Chip tone={snap?.authorization.physicalLive === "ACCEPTED" ? "success" : "warning"} testId="physical-live-state"
        data={snap?.authorization.physicalLive ?? "unknown"}>{`${c.physical}: ${accepted ? p.settingOn : p.settingOff}`}</Chip></div>
    <p className="lns-muted text-xs">{c.payload}</p>

    <div className="rounded-md border border-line-strong px-3" data-testid="physical-setting" data-enabled={accepted}>
      <Fold title={p.settingTitle} aside={accepted ? p.settingOn : p.settingOff}>
      <p className="text-sm">{p.settingWhat}</p>
      <p className="lns-muted text-xs">{p.settingNoCapture}</p>
      {accepted ? <>
        <Button variant="danger" disabled={working} data-testid="physical-disable"
          onClick={() => void run(() => request(`${LIVE_BASE}/settings/physical`, { method: "POST", parse: parseSetting, body: { enabled: false } }),
            () => setAcks(NO_ACK))}>{p.disable}</Button>
        <p className="lns-muted text-xs">{p.disableNote}</p>
      </> : <fieldset className="space-y-1" disabled={working}>
        {SETTING_ACKNOWLEDGEMENTS.map(a => <label key={a} className="flex items-start gap-2 text-sm">
          <input type="checkbox" data-testid={`ack-${a}`} checked={acks[a] ?? false} onChange={e => setAcks(s => ({ ...s, [a]: e.target.checked }))} />{p.acks[a]}</label>)}
        <Button disabled={working || !SETTING_ACKNOWLEDGEMENTS.every(a => acks[a])} data-testid="physical-enable"
          onClick={() => void run(() => request(`${LIVE_BASE}/settings/physical`, { method: "POST", parse: parseSetting,
            body: { enabled: true, acknowledgements: Object.fromEntries(SETTING_ACKNOWLEDGEMENTS.map(a => [a, true])) } }),
            () => setAcks(NO_ACK))}>{p.enable}</Button>
      </fieldset>}
      </Fold></div>

    <div className="flex flex-wrap gap-2">
      <Button disabled={running || working} onClick={() => void run(() => request(`${LIVE_BASE}/adapters/refresh`, { method: "POST", body: {}, parse: ignoreBody }))}
        data-testid="refresh-adapters">{c.refresh}</Button>
      <StopButton stop={stop} label={c.stop} locale={locale} testId="stop-capture" disabled={!running || working}
        serverStopping={snap?.session.state === "stopping"} onDone={onChanged} />
    </div>
    {/* Phones and tablets: the bar at the bottom edge says it, once. */}
    {!compact && <StopNotice stop={stop} known={snap !== null} locale={locale} testId="stop-capture-note" />}
    <p className="lns-muted text-xs">{c.refreshNote}</p>

    {activeAuths.length > 0 && <div className="space-y-1" data-testid="active-authorizations">
      <p className="lns-label">{p.activeAuths}</p>
      <ul className="space-y-1">{activeAuths.map(a => <li key={a.id} className="flex flex-wrap items-center gap-2 text-sm" data-testid="authorization-row">
        <Chip tone="primary">{c.category[a.networkCategory] ?? a.networkCategory} · {a.networkTag}</Chip>
        <span className="lns-muted">{a.used ? p.used : p.unused} · {p.expires} {a.expiresAt.slice(11, 19)}</span>
        <Button variant="danger" disabled={working} data-testid="revoke-authorization"
          onClick={() => void run(() => request(`${LIVE_BASE}/authorizations/${encodeURIComponent(a.id)}/revoke`, { method: "POST", body: {}, parse: ignoreBody }),
          )}>{p.revoke}</Button></li>)}</ul>
    </div>}

    {/* While a session runs no adapter can be chosen: on a phone the list steps aside. */}
    <Fold plain={!(compact && running)} title={c.adapters} aside={snap?.adapters.length ?? 0} testId="adapters-fold">
    <fieldset className="space-y-2" disabled={running || working}>
      <legend className="lns-label">{c.adapters}</legend>
      {!snap?.adapters.length ? <p className="lns-empty" data-testid="no-adapter" data-dependency={snap?.session.dependency ?? ""}>
        {t.errors[snap?.session.dependency ?? ""] ?? t.empty.noAdapter}</p> :
        snap.adapters.map(a => <label key={a.id} className={`lns-adapter ${selected === a.id ? "is-selected" : ""}`} data-testid={`adapter-${a.kind}`}>
          <input type="radio" name="lns-adapter" value={a.id} checked={selected === a.id} onChange={() => { setSelected(a.id); setAttested(NO_ATTESTATION); setError(""); }} />
          <span className="min-w-0 flex-1">
            <span className="block truncate font-medium">{a.name}</span>
            <span className="flex flex-wrap gap-1 pt-1">
              <Chip tone={a.kind === "isolated_lab" ? "muted" : "primary"}>{a.kind === "isolated_lab" ? c.lab : c.physical}</Chip>
              <Chip tone={a.ready ? "success" : "muted"}>{a.ready ? c.ready : c.notReady}</Chip>
              {a.network && <Chip tone={a.network.category === "Private" ? "muted" : "warning"}>
                {c.category[a.network.category] ?? a.network.category}{a.network.tag ? ` · ${a.network.tag}` : ""}</Chip>}
            </span>
          </span>
        </label>)}
    </fieldset></Fold>

    {adapter && decision && <div className="space-y-2" data-testid="start-gates" data-allowed={decision.allowed}>
      <p className="lns-label">{c.gates}</p>
      {decision.allowed ? <p className="lns-gate is-pass">✓ {c.allowed}</p> :
        <ul className="space-y-1">{decision.reasons.map(r => <li key={r} className="lns-gate is-fail" data-reason={r}>✕ {t.reasons[r] ?? t.notAllowed}</li>)}</ul>}
      {adapter.kind === "physical" && decision.reasons.includes("physical_live_not_accepted") &&
        <Notice tone="warning">{c.physicalBlocked}</Notice>}
    </div>}

    {adapter?.kind === "isolated_lab" && !running && <div className="space-y-2">
      <label className="block text-sm">{c.labScope}<input className={CONTROL} value={labScope} maxLength={200} onChange={e => setLabScope(e.target.value)} /></label>
      <label className="block text-sm">{c.minutes}<select className={CONTROL} value={minutes} onChange={e => setMinutes(Number(e.target.value))}>
        {[5, 10, 20, 30].map(m => <option key={m} value={m}>{m}</option>)}</select></label>
      <Button variant="primary" disabled={working || !labScope.trim() || !snap?.authorization.canStart || !adapter.ready || !decision?.allowed} data-testid="start-lab"
        onClick={() => void startLab(adapter.id)}>{c.startLab}</Button>
    </div>}

    {adapter?.kind === "physical" && !running && <div className="space-y-3" data-testid="physical-authorization">
      <p className="lns-label">{p.wizardTitle}</p>
      <label className="block text-sm">{p.authMinutes}<select className={CONTROL} value={auth.durationMinutes} data-testid="auth-minutes"
        onChange={e => setAuth(s => ({ ...s, durationMinutes: Number(e.target.value) }))}>
        {DURATIONS.map(m => <option key={m} value={m}>{m}</option>)}</select></label>
      {/* One tick by the user covers the six statements, all shown; the server still records each of them. */}
      <label className="flex items-start gap-2 rounded-md border border-line-strong p-3 text-sm" data-testid="attestations">
        <input type="checkbox" data-testid="attest-all" checked={allAttested}
          onChange={e => setAttested(Object.fromEntries(ATTESTATIONS.map(a => [a, e.target.checked])) as Record<Attestation, boolean>)} />
        <span><span className="block font-medium">{p.attestAll}</span>
          <ul className="lns-muted mt-1 list-disc space-y-0.5 pl-4 text-xs">{ATTESTATIONS.map(a => <li key={a}>{p.attestations[a]}</li>)}</ul></span>
      </label>
      <Button variant="primary" disabled={working || !allAttested || !snap?.authorization.canStart || !accepted || !adapter.ready
        || snap.authorization.npcap !== "PASS" || !decision || decision.kind !== "physical"
        || (!decision.allowed && !decision.reasons.length) || decision.reasons.some(r => !STARTABLE.has(r))}
        data-testid="start-physical" onClick={() => void startPhysical(adapter.id)}>{c.startPhysical}</Button>
    </div>}

    {error && <Notice tone="warning"><span data-testid="control-error" data-code={error}>{plainError(locale, error, t.errors)}</span></Notice>}
  </section>;
}
