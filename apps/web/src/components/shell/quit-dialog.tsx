"use client";

import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Button, Dialog } from "@/components/ui/primitives";
import { commandLabels } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { ignoreBody } from "@/lib/api";

type Phase = "ask" | "sending" | "closing" | "refused" | "unknown";

/** Closes the application on this computer, after a question. It says that it closes only after the server agreed. */
export function QuitDialog({ locale, onClose }: { locale: Locale; onClose: () => void }) {
  const t = commandLabels[locale].quit;
  const { request } = useSession();
  const [phase, setPhase] = useState<Phase>("ask");
  const quit = async () => {
    setPhase("sending");
    const reply = await request("/api/v1/windows/shutdown", { method: "POST", body: {}, parse: ignoreBody });
    setPhase(reply.ok ? "closing" : reply.failure.kind === "api" ? "refused" : "unknown");
  };
  const done = phase === "closing";
  return <Dialog title={done ? t.closing : t.title} testId="quit-dialog" closeOnBackdrop={false} onClose={() => { if (phase !== "sending") onClose(); }}>
    <div className="ak-quit" data-phase={phase}>
      <p>{done ? t.closingNote : t.note}</p>
      <p role="status" className="ak-fine">{phase === "refused" ? t.refused : phase === "unknown" ? t.unknown : phase === "sending" ? t.sending : ""}</p>
      {!done && <div>
        <Button onClick={onClose} disabled={phase === "sending"} data-testid="quit-cancel">{t.cancel}</Button>
        <Button variant="danger" onClick={() => void quit()} loading={phase === "sending"} data-testid="quit-confirm">{t.confirm}</Button>
      </div>}
    </div>
  </Dialog>;
}
