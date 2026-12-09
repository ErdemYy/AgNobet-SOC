"use client";

import { useId, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { apiFailureCode } from "@/lib/api";
import { format } from "@/lib/format";
import { errorMessage } from "@/lib/error-messages";
import {
  blankToNull,
  isStaleSensorUpdate,
  registerSensor,
  SENSOR_KINDS,
  SENSOR_MODES,
  updateSensor,
  validateSensorForm,
  type Sensor,
  type SensorFieldError,
  type SensorFormValues,
  type SensorKind,
  type SensorMode,
  type SensorPatch,
} from "@/lib/sensors";

import { Button, CheckboxField, CONTROL, FieldShell, Notice, SelectField, TextField } from "../ui/primitives";
import { SensorCapabilities, type SensorLabels } from "./sensor-status";

interface Values extends SensorFormValues {
  kind: SensorKind;
  mode: SensorMode;
  enabled: boolean;
  analyst_visible: boolean;
}

const EMPTY: Values = {
  name: "",
  kind: "suricata",
  mode: "remote",
  engine_version: "",
  config_version: "",
  description: "",
  hostname: "",
  network_scope: "",
  enabled: true,
  analyst_visible: true,
};

function fromSensor(s: Sensor): Values {
  return {
    name: s.name,
    kind: s.kind,
    mode: s.mode,
    engine_version: s.engine_version ?? "",
    config_version: s.config_version ?? "",
    description: s.description ?? "",
    hostname: s.hostname ?? "",
    network_scope: s.network_scope ?? "",
    enabled: s.enabled,
    analyst_visible: s.analyst_visible,
  };
}

const TEXT_FIELDS = ["engine_version", "config_version", "description", "hostname", "network_scope"] as const;

/**
 * Register (no `sensor`) or edit (`sensor`) form. Kind and mode are immutable
 * after registration, so the edit form shows them read-only. Admin-only: the
 * parent renders it only for admins and the API enforces it regardless.
 */
export function SensorForm({
  labels,
  sensor,
  onSaved,
  onCancel,
  onReload,
}: {
  labels: SensorLabels;
  sensor?: Sensor;
  onSaved: (saved: Sensor) => void;
  onCancel?: () => void;
  onReload?: () => void;
}) {
  const { request } = useSession();
  const t = labels.form;
  const editing = sensor !== undefined;
  const [values, setValues] = useState<Values>(sensor ? fromSensor(sensor) : EMPTY);
  const [fieldErrors, setFieldErrors] = useState<SensorFieldError[]>([]);
  const [apiError, setApiError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [conflict, setConflict] = useState(false);
  const descId = useId();

  const set = <K extends keyof Values>(key: K, value: Values[K]) => {
    setValues((v) => ({ ...v, [key]: value }));
    setSaved(null);
  };
  const err = (field: SensorFieldError) => (fieldErrors.includes(field) ? t.fieldErrors[field] : null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy || conflict) return;
    const problems = validateSensorForm(values);
    setFieldErrors(problems);
    setApiError(null);
    setSaved(null);
    if (problems.length > 0) return;

    setBusy(true);
    let result;
    if (editing) {
      const initial = fromSensor(sensor);
      const patch: SensorPatch = {};
      if (values.name.trim() !== initial.name) patch.name = values.name.trim();
      for (const key of TEXT_FIELDS) {
        if (values[key].trim() !== initial[key].trim()) patch[key] = blankToNull(values[key]);
      }
      if (values.enabled !== initial.enabled) patch.enabled = values.enabled;
      if (values.analyst_visible !== initial.analyst_visible) patch.analyst_visible = values.analyst_visible;
      if (Object.keys(patch).length === 0) {
        setBusy(false);
        onCancel?.();
        return;
      }
      result = await updateSensor(request, sensor.id, { ...patch, expected_updated_at: sensor.updated_at });
    } else {
      result = await registerSensor(request, {
        name: values.name.trim(),
        kind: values.kind,
        mode: values.mode,
        engine_version: blankToNull(values.engine_version),
        config_version: blankToNull(values.config_version),
        description: blankToNull(values.description),
        hostname: blankToNull(values.hostname),
        network_scope: blankToNull(values.network_scope),
        enabled: values.enabled,
        analyst_visible: values.analyst_visible,
      });
    }
    setBusy(false);

    if (!result.ok) {
      const code = apiFailureCode(result.failure);
      const changed = editing && isStaleSensorUpdate(code);
      setApiError(changed ? labels.errors.sensor_changed : errorMessage(labels.errors, result.failure));
      setConflict(changed);
      return;
    }
    if (editing) {
      setSaved(t.updated);
    } else {
      setValues(EMPTY);
      setSaved(format(t.saved, { name: result.data.name }));
    }
    onSaved(result.data);
  }

  return (
    <form onSubmit={(e) => void onSubmit(e)} noValidate className="space-y-5" data-testid={editing ? "sensor-edit-form" : "sensor-register-form"}>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label={t.name}
          hint={t.nameHint}
          error={err("name")}
          value={values.name}
          onChange={(e) => set("name", e.target.value)}
          required
          maxLength={64}
          autoComplete="off"
          data-testid="sensor-name"
        />
        {editing ? (
          <div className="grid grid-cols-2 gap-4" data-testid="sensor-immutable">
            <ReadOnly label={t.kind} value={labels.kinds[sensor.kind]} />
            <ReadOnly label={t.mode} value={labels.modes[sensor.mode]} />
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4">
            <SelectField
              label={t.kind}
              value={values.kind}
              onChange={(e) => set("kind", e.target.value as SensorKind)}
              options={SENSOR_KINDS.map((k) => ({ value: k, label: labels.kinds[k] }))}
              data-testid="sensor-kind"
            />
            <SelectField
              label={t.mode}
              value={values.mode}
              onChange={(e) => set("mode", e.target.value as SensorMode)}
              options={SENSOR_MODES.map((m) => ({ value: m, label: labels.modes[m] }))}
              data-testid="sensor-mode"
            />
          </div>
        )}
        {!editing && <p className="text-xs leading-relaxed text-muted sm:col-span-2">{t.modeHint}</p>}
        <div className="space-y-2 sm:col-span-2">
          <SensorCapabilities mode={values.mode} labels={labels} />
          <p className="text-xs leading-relaxed text-muted">{labels.panel.capabilityHint}</p>
        </div>
        <TextField
          label={t.engineVersion}
          optionalLabel={t.optional}
          error={err("engine_version")}
          value={values.engine_version}
          onChange={(e) => set("engine_version", e.target.value)}
          maxLength={64}
          autoComplete="off"
        />
        <TextField
          label={t.configVersion}
          optionalLabel={t.optional}
          error={err("config_version")}
          value={values.config_version}
          onChange={(e) => set("config_version", e.target.value)}
          maxLength={64}
          autoComplete="off"
        />
        <TextField
          label={t.hostname}
          optionalLabel={t.optional}
          error={err("hostname")}
          value={values.hostname}
          onChange={(e) => set("hostname", e.target.value)}
          maxLength={253}
          autoComplete="off"
        />
        <TextField
          label={t.networkScope}
          optionalLabel={t.optional}
          hint={t.networkScopeHint}
          error={err("network_scope")}
          value={values.network_scope}
          onChange={(e) => set("network_scope", e.target.value)}
          autoComplete="off"
          spellCheck={false}
          className="font-mono"
        />
        <div className="sm:col-span-2">
          <FieldShell id={descId} label={t.description} optionalLabel={t.optional} error={err("description")}>
            <textarea
              id={descId}
              rows={3}
              maxLength={500}
              value={values.description}
              onChange={(e) => set("description", e.target.value)}
              aria-invalid={err("description") ? true : undefined}
              className={CONTROL}
            />
          </FieldShell>
        </div>
      </div>

      <div className="flex flex-wrap gap-x-8 gap-y-3">
        <CheckboxField label={t.enabled} checked={values.enabled} onChange={(v) => set("enabled", v)} testId="sensor-enabled" />
        <CheckboxField label={t.analystVisible} checked={values.analyst_visible} onChange={(v) => set("analyst_visible", v)} testId="sensor-visible" />
      </div>

      {apiError && (
        <Notice tone="danger" testId="sensor-form-error">
          {apiError}
        </Notice>
      )}
      {saved && (
        <Notice tone="success" testId="sensor-form-saved">
          {saved}
        </Notice>
      )}

      <div className="flex flex-wrap gap-3">
        <Button type="submit" variant="primary" loading={busy} disabled={conflict} data-testid="sensor-submit">
          {editing ? (busy ? t.saving : t.save) : busy ? t.submitting : t.submit}
        </Button>
        {conflict && onReload && <Button type="button" onClick={onReload}>{labels.refresh}</Button>}
        {onCancel && (
          <Button type="button" onClick={onCancel} disabled={busy}>
            {t.cancel}
          </Button>
        )}
      </div>
    </form>
  );
}

function ReadOnly({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <p className="mb-1.5 text-sm text-fg">{label}</p>
      <p className="rounded-md border border-line bg-surface/50 px-3 py-2.5 text-sm text-muted">{value}</p>
    </div>
  );
}
