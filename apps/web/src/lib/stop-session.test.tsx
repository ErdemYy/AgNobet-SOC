import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { StopButton, StopNotice } from "@/components/live-network/stop-control";
import type { ApiResult, RequestFn } from "./api";
import { CONFIRM_MS, DONE_MS, useStop } from "./stop-session";

let answer: (r: ApiResult<true>) => void;
const makeRequest = () => vi.fn(() => new Promise((r) => { answer = r as typeof answer; })) as unknown as RequestFn;
let request: RequestFn;
const Panel = ({ active, locale = "tr" }: { active: boolean | null; locale?: "tr" | "en" }) => {
  const stop = useStop("capture", request, active);
  return <><StopButton stop={stop} label="STOP-LABEL" locale={locale} testId="one" /><StopButton stop={stop} label="STOP-LABEL" locale={locale} testId="two" />
    <StopNotice stop={stop} known={active !== null} locale={locale} testId="note" /></>;
};
const press = () => fireEvent.click(screen.getByTestId("one"));
const reply = (r: ApiResult<true>) => act(async () => { answer(r); });
const note = () => screen.getByTestId("note");

beforeEach(() => { vi.useFakeTimers(); request = makeRequest(); });
afterEach(() => vi.useRealTimers());

describe("stopping a session", () => {
  it.each([["tr", "Durduruluyor…", "Durduruldu"], ["en", "Stopping…", "Stopped"]] as const)(
    "says so at once and says stopped only after the server's status confirms it (%s)", async (locale, doing, done) => {
      const view = render(<Panel active locale={locale} />);
      press();
      for (const id of ["one", "two"]) { expect(screen.getByTestId(id)).toHaveTextContent(doing); expect(screen.getByTestId(id)).toBeDisabled(); }
      await reply({ ok: true, data: true });                 // the reply alone proves nothing
      expect(note()).toHaveTextContent(doing);
      expect(document.body).not.toHaveTextContent(done);
      view.rerender(<Panel active={false} locale={locale} />);
      expect(note()).toHaveTextContent(done);
      act(() => { vi.advanceTimersByTime(DONE_MS); });
      expect(screen.queryByTestId("note")).toBeNull();
    });

  it("sends one request however often and wherever it is pressed", async () => {
    render(<Panel active />);
    press(); press(); fireEvent.click(screen.getByTestId("two"));
    expect(request).toHaveBeenCalledTimes(1);
    expect(request).toHaveBeenCalledWith("/api/v1/live/session/stop", expect.objectContaining({ method: "POST", body: {} }));
  });

  it("shows a refusal in words, keeps its code for support and can be tried again", async () => {
    render(<Panel active />);
    press();
    await reply({ ok: false, failure: { kind: "api", status: 403, code: "forbidden", retryAfter: null, fields: [] } });
    expect(note()).toHaveAttribute("data-phase", "refused");
    expect(note()).toHaveAttribute("data-code", "forbidden");
    expect(note()).not.toHaveTextContent("forbidden");
    expect(screen.getByTestId("one")).toBeEnabled();
    press();
    expect(request).toHaveBeenCalledTimes(2);
  });

  it("claims nothing when the connection is lost, before or after the request", async () => {
    const view = render(<Panel active />);
    press();
    view.rerender(<Panel active={null} />);
    expect(note()).toHaveAttribute("data-phase", "lost");
    await reply({ ok: false, failure: { kind: "network" } });
    expect(note()).toHaveTextContent("durup durmadığı bilinmiyor");
    view.rerender(<Panel active={false} />);                  // the server answers again and nothing runs
    expect(note()).toHaveAttribute("data-phase", "stopped");
  });

  it("reports a missing confirmation, allows another try and still accepts a late one", async () => {
    const view = render(<Panel active />);
    press();
    await reply({ ok: true, data: true });
    act(() => { vi.advanceTimersByTime(CONFIRM_MS); });
    expect(note()).toHaveAttribute("data-phase", "timeout");
    expect(screen.getByTestId("one")).toBeEnabled();
    view.rerender(<Panel active={false} />);
    expect(note()).toHaveAttribute("data-phase", "stopped");
  });
});
