"use client";

import { Button, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { CONFIRM_MS, type StopState, type useStop } from "@/lib/stop-session";

const L = {
  tr: {
    stopping: "Durduruluyor…", waiting: "Sunucunun onayı bekleniyor.", stopped: "Durduruldu.",
    refused: "Durdurulamadı: sunucu isteği kabul etmedi. İzleme sürüyor olabilir. Yeniden deneyin.",
    lost: "Sunucuya ulaşılamıyor. İzlemenin durup durmadığı bilinmiyor. Bağlantı gelince yeniden deneyin.",
    timeout: `Sunucu ${CONFIRM_MS / 1000} saniyede durduğunu bildirmedi. İzleme sürüyor olabilir. Yeniden deneyin.`,
  },
  en: {
    stopping: "Stopping…", waiting: "Waiting for the server to confirm.", stopped: "Stopped.",
    refused: "Could not stop: the server refused the request. Monitoring may still be running. Try again.",
    lost: "The server cannot be reached. It is not known whether monitoring has stopped. Try again when the connection is back.",
    timeout: `The server did not report a stop within ${CONFIRM_MS / 1000} seconds. Monitoring may still be running. Try again.`,
  },
};
export const stoppingText = (locale: Locale) => L[locale].stopping;

type Stop = ReturnType<typeof useStop>;

/** Changes its text at once and cannot be pressed twice; `serverStopping` covers a stop that was asked for elsewhere. */
export function StopButton({ stop, label, locale, testId, disabled = false, serverStopping = false, className, onDone }: {
  stop: Stop; label: string; locale: Locale; testId: string; disabled?: boolean; serverStopping?: boolean; className?: string; onDone?: () => void;
}) {
  const waiting = stop.phase === "stopping" || serverStopping;
  return <Button variant="danger" disabled={disabled || waiting} aria-busy={waiting || undefined} data-testid={testId} data-phase={waiting ? "stopping" : stop.phase}
    {...(className ? { className } : {})} onClick={() => void stop.stop().then(onDone)}>{waiting ? L[locale].stopping : label}</Button>;
}

/** What is known about the stop. `known` false: the server's status cannot be read, so nothing is claimed. */
export function StopNotice({ stop, known, locale, testId, stopped }: {
  stop: StopState; known: boolean; locale: Locale; testId: string; stopped?: string | undefined;
}) {
  const t = L[locale];
  const phase = stop.phase === "stopping" && !known ? "lost" : stop.phase;
  if (phase === "idle") return null;
  const text = phase === "stopping" ? `${t.stopping} ${t.waiting}` : phase === "stopped" ? stopped ?? t.stopped
    : t[phase];
  return <Notice tone={phase === "stopping" || phase === "stopped" ? "info" : "warning"} live><span data-testid={testId} data-phase={phase} data-code={phase === "refused" ? stop.code : undefined}>{text}</span></Notice>;
}
