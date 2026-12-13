"use client";

import { useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, CONTROL, Chip, Notice } from "@/components/ui/primitives";
import type { LiveNetworkLabels } from "@/i18n/live-network";
import { apiFailureCode, ignoreBody } from "@/lib/api";
import { ATTESTATIONS, AUTH_DEFAULT_MINUTES, AUTH_MAX_MINUTES, LIVE_BASE, SETTING_ACKNOWLEDGEMENTS, type AdapterRow,
  type Attestation, type AuthorizationBody, type LiveSnapshot } from "@/lib/live-network";
import { isRec } from "@/lib/validate";

const CONSENTS = "/api/v1/windows/live/consents";
const parseToken = (raw: unknown) => isRec(raw) && typeof raw.token === "string" && typeof raw.id === "string"
  ? { id: raw.id, token: raw.token } : null;
const parseAuth = (raw: unknown) => isRec(raw) && typeof raw.id === "string" && raw.state === "active" ? raw : null;
const parseSetting = (raw: unknown) => isRec(raw) && typeof raw.enabled === "boolean" ? raw : null;
const NO_ATTESTATION = Object.fromEntries(ATTESTATIONS.map(a => [a, false])) as Record<Attestation, boolean>;
const NO_ACK = Object.fromEntries(SETTING_ACKNOWLEDGEMENTS.map(a => [a, false])) as Record<string, boolean>;
const DURATIONS = [5, 10, 15, 20, 30].filter(m => m <= AUTH_MAX_MINUTES);

/**
 * Capture Session Controls. Every decision shown here comes from the API (`adapters[].decision`); the buttons only
 * reflect it. Tokens live in memory for one start and are never displayed or stored.
 */
export function SessionControls({ snap, t, onChanged }: { snap: LiveSnapshot | null; t: LiveNetworkLabels; onChanged: () => void }) {
  const c = t.controls;
  const { request, isAdmin } = useSession();
  const [selected, setSelected] = useState("");
  const [token, setToken] = useState<{ interface: string; token: string } | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [minutes, setMinutes] = useState(10);
  const [labScope, setLabScope] = useState<string>(c.labScopeDefault);
  const [auth, setAuth] = useState<Omit<AuthorizationBody, "interface" | "attestations">>(
    { scopeKind: "own_home_network", scope: "", durationMinutes: AUTH_DEFAULT_MINUTES });
  const [attested, setAttested] = useState<Record<Attestation, boolean>>(NO_ATTESTATION);
  const [acks, setAcks] = useState<Record<string, boolean>>(NO_ACK);
  const [confirm, setConfirm] = useState(false);
  const p = t.physical;
  const accepted = snap?.authorization.physicalLive === "ACCEPTED";
  const allAttested = ATTESTATIONS.every(a => attested[a]);
  const activeAuths = snap?.authorization.authorizations ?? [];

  const running = ["starting", "running", "stopping"].includes(snap?.session.state ?? "");
  const adapter: AdapterRow | undefined = snap?.adapters.find(a => a.id === selected);
  const decision = adapter?.decision;
  const haveToken = token !== null && token.interface === selected;

  async function run<T>(fn: () => Promise<{ ok: true; data: T } | { ok: false; failure: Parameters<typeof apiFailureCode>[0] }>, then?: (d: T) => void) {
    setWorking(true); setError("");
    try {
      const res = await fn();
      if (res.ok) then?.(res.data);
      else setError(apiFailureCode(res.failure));
    } finally { setWorking(false); onChanged(); }
  }

  if (!isAdmin) return <section className="lns-panel" aria-labelledby="lns-controls"><h2 id="lns-controls" className="lns-h2">{c.title}</h2>
    <p className="lns-muted">{c.analyst}</p><p className="lns-muted">{c.payload}</p></section>;

  return <section className="lns-panel space-y-4" aria-labelledby="lns-controls" data-testid="session-controls">
    <div className="lns-panel-head"><h2 id="lns-controls" className="lns-h2">{c.title}</h2>
      <Chip tone={snap?.authorization.physicalLive === "ACCEPTED" ? "success" : "warning"} testId="physical-live-state"
        data={snap?.authorization.physicalLive ?? "unknown"}>{snap?.authorization.physicalLive === "ACCEPTED" ? "PHYSICAL · ACCEPTED" : "PHYSICAL · BLOCKED"}</Chip></div>
    <p className="lns-muted text-xs">{c.payload}</p>

    <div className="space-y-2 rounded border p-3" data-testid="physical-setting" data-enabled={accepted}>
      <div className="lns-panel-head"><p className="lns-label">{p.settingTitle}</p>
        <Chip tone={accepted ? "success" : "warning"}>{accepted ? p.settingOn : p.settingOff}</Chip></div>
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
    </div>

    <div className="flex flex-wrap gap-2">
      <Button disabled={running || working} onClick={() => void run(() => request(`${LIVE_BASE}/adapters/refresh`, { method: "POST", body: {}, parse: ignoreBody }))}
        data-testid="refresh-adapters">{c.refresh}</Button>
      <Button variant="danger" disabled={!running || working} data-testid="stop-capture"
        onClick={() => void run(() => request(`${LIVE_BASE}/session/stop`, { method: "POST", body: {}, parse: ignoreBody }), () => setToken(null))}>{c.stop}</Button>
    </div>
    <p className="lns-muted text-xs">{c.refreshNote}</p>

    {activeAuths.length > 0 && <div className="space-y-1" data-testid="active-authorizations">
      <p className="lns-label">{p.activeAuths}</p>
      <ul className="space-y-1">{activeAuths.map(a => <li key={a.id} className="flex flex-wrap items-center gap-2 text-sm" data-testid="authorization-row">
        <Chip tone="primary">{c.category[a.networkCategory] ?? a.networkCategory} · {a.networkTag}</Chip>
        <span className="lns-muted">{a.used ? p.used : p.unused} · {p.expires} {a.expiresAt.slice(11, 19)}</span>
        <Button variant="danger" disabled={working} data-testid="revoke-authorization"
          onClick={() => void run(() => request(`${LIVE_BASE}/authorizations/${encodeURIComponent(a.id)}/revoke`, { method: "POST", body: {}, parse: ignoreBody }),
            () => setToken(null))}>{p.revoke}</Button></li>)}</ul>
    </div>}

    <fieldset className="space-y-2" disabled={running || working}>
      <legend className="lns-label">{c.adapters}</legend>
      {!snap?.adapters.length ? <p className="lns-empty" data-testid="no-adapter" data-dependency={snap?.session.dependency ?? ""}>
        {t.errors[snap?.session.dependency ?? ""] ?? t.empty.noAdapter}</p> :
        snap.adapters.map(a => <label key={a.id} className={`lns-adapter ${selected === a.id ? "is-selected" : ""}`} data-testid={`adapter-${a.kind}`}>
          <input type="radio" name="lns-adapter" value={a.id} checked={selected === a.id} onChange={() => { setSelected(a.id); setError(""); }} />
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
    </fieldset>

    {adapter && decision && <div className="space-y-2" data-testid="start-gates" data-allowed={decision.allowed}>
      <p className="lns-label">{c.gates}</p>
      {decision.allowed ? <p className="lns-gate is-pass">✓ {c.allowed}</p> :
        <ul className="space-y-1">{decision.reasons.map(r => <li key={r} className="lns-gate is-fail" data-reason={r}>✕ {t.reasons[r] ?? r}</li>)}</ul>}
      {adapter.kind === "physical" && decision.reasons.includes("physical_live_not_accepted") &&
        <Notice tone="warning">{c.physicalBlocked}</Notice>}
    </div>}

    {adapter?.kind === "isolated_lab" && !running && <div className="space-y-2">
      <label className="block text-sm">{c.labScope}<input className={CONTROL} value={labScope} maxLength={200} onChange={e => setLabScope(e.target.value)} /></label>
      <label className="block text-sm">{c.minutes}<select className={CONTROL} value={minutes} onChange={e => setMinutes(Number(e.target.value))}>
        {[5, 10, 20, 30].map(m => <option key={m} value={m}>{m}</option>)}</select></label>
      <Button disabled={working || !labScope.trim() || haveToken} data-testid="create-lab-consent"
        onClick={() => void run(() => request(CONSENTS, { method: "POST", parse: parseToken, body: {
          interface: adapter.id, purpose: "virtual_lab_portscan", durationMinutes: minutes, condition: null, scope: labScope.trim(), noRawPcap: true } }),
        d => setToken({ interface: adapter.id, token: d.token }))}>{c.labConsent}</Button>
    </div>}

    {adapter?.kind === "physical" && !running && <div className="space-y-2" data-testid="physical-authorization">
      <p className="lns-label">{p.wizardTitle}</p>
      <p className="lns-muted text-xs">{p.wizardLead}</p>
      <label className="block text-sm">{c.scopeKind}<select className={CONTROL} value={auth.scopeKind}
        onChange={e => setAuth(s => ({ ...s, scopeKind: e.target.value as AuthorizationBody["scopeKind"] }))}>
        {Object.entries(c.scopeKinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="block text-sm">{c.scopeText}<input className={CONTROL} value={auth.scope} maxLength={200}
        onChange={e => setAuth(s => ({ ...s, scope: e.target.value }))} /></label>
      <label className="block text-sm">{p.authMinutes}<select className={CONTROL} value={auth.durationMinutes} data-testid="auth-minutes"
        onChange={e => setAuth(s => ({ ...s, durationMinutes: Number(e.target.value) }))}>
        {DURATIONS.map(m => <option key={m} value={m}>{m}</option>)}</select></label>
      <fieldset className="space-y-1" data-testid="attestations">
        {ATTESTATIONS.map(a => <label key={a} className="flex items-start gap-2 text-sm">
          <input type="checkbox" data-testid={`attest-${a}`} checked={attested[a]} onChange={e => setAttested(s => ({ ...s, [a]: e.target.checked }))} />
          {p.attestations[a]}</label>)}
      </fieldset>
      <p className="lns-muted text-xs">{p.authBinding}</p>
      <Button disabled={working || !allAttested || !auth.scope.trim()} data-testid="save-authorization"
        onClick={() => void run(() => request(`${LIVE_BASE}/authorizations`, { method: "POST", parse: parseAuth, body: {
          interface: adapter.id, scopeKind: auth.scopeKind, scope: auth.scope.trim(),
          attestations: Object.fromEntries(ATTESTATIONS.map(a => [a, true])) as AuthorizationBody["attestations"],
          durationMinutes: auth.durationMinutes } }), () => setAttested(NO_ATTESTATION))}>{c.saveAuth}</Button>
      <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={confirm} onChange={e => setConfirm(e.target.checked)} />{c.confirm}</label>
      <Button disabled={working || !confirm || haveToken || decision?.reasons.some(r => r !== "physical_live_not_accepted" && r !== "npcap_not_verified")}
        data-testid="create-physical-consent"
        onClick={() => void run(() => request(CONSENTS, { method: "POST", parse: parseToken, body: {
          interface: adapter.id, purpose: "physical_live_monitoring", durationMinutes: Math.min(auth.durationMinutes, AUTH_MAX_MINUTES), condition: null,
          scope: auth.scope.trim() || c.scopeKinds[auth.scopeKind]!, noRawPcap: true } }),
        d => setToken({ interface: adapter.id, token: d.token }))}>{c.physicalConsent}</Button>
    </div>}

    {haveToken && <p className="text-sm" data-testid="consent-ready"><Chip tone="primary">{c.consentReady}</Chip></p>}
    {haveToken && adapter?.kind === "physical" && <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 rounded border p-3 text-sm" data-testid="start-summary">
      <dt className="lns-label col-span-2">{p.summaryTitle} · {p.sources.real_live}</dt>
      <dt>{p.summaryAdapter}</dt><dd data-testid="summary-adapter">{adapter.name}</dd>
      <dt>{p.summaryNetwork}</dt><dd>{adapter.network ? `${c.category[adapter.network.category] ?? adapter.network.category}${adapter.network.tag ? ` · ${adapter.network.tag}` : ""}` : "—"}</dd>
      <dt>{p.summaryDuration}</dt><dd>{Math.min(auth.durationMinutes, AUTH_MAX_MINUTES)} {p.unit}</dd>
      <dt>{p.summaryData}</dt><dd>{p.summaryDataValue}</dd>
      <dt>{p.summaryLimits}</dt><dd>{p.summaryLimitsValue}</dd>
      <dd className="lns-muted col-span-2 text-xs">{p.startNote}</dd>
    </dl>}
    <Button variant="primary" data-testid="start-capture" disabled={!adapter || !decision?.allowed || !haveToken || running || working}
      onClick={() => void run(() => request(`${LIVE_BASE}/session/start`, { method: "POST", parse: ignoreBody,
        body: { interface: selected, consent: token!.token } }), () => setToken(null))}>{c.start}</Button>
    {error && <Notice tone="warning"><span data-testid="control-error" data-code={error}>{t.errors[error] ?? error}</span></Notice>}
  </section>;
}
