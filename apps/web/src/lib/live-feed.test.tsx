import { act, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SNAPSHOT_IDLE } from "@/lib/live-feed.fixtures";
import type { RequestFn } from "@/lib/api";
import { HIDDEN_RELEASE_MS, useLiveFeed, useOpenFeed } from "./live-feed";

class Source {
  static open: Source[] = [];
  static made = 0;
  onerror: (() => void) | null = null;
  listeners: Record<string, (e: MessageEvent) => void> = {};
  constructor() { Source.made += 1; Source.open.push(this); }
  addEventListener(name: string, fn: (e: MessageEvent) => void) { this.listeners[name] = fn; }
  close() { Source.open = Source.open.filter(s => s !== this); }
  send(name: string, data: unknown) { act(() => this.listeners[name]!({ data: JSON.stringify(data) } as MessageEvent)); }
}

let up = true;
const makeRequest = () => vi.fn(async () => (up ? { ok: true, data: SNAPSHOT_IDLE } : { ok: false, failure: { kind: "network" } })) as unknown as RequestFn;
const expire = vi.fn();
const User = ({ id, request }: { id: string; request: RequestFn }) => {
  const f = useLiveFeed({ request, expire });
  return <p data-testid={id} data-state={f.state} data-epoch={f.epoch} data-snap={f.snap !== null} />;
};
const Bar = () => <p data-testid="bar">{useOpenFeed()?.state ?? "closed"}</p>;
const hide = (hidden: boolean) => {
  Object.defineProperty(document, "hidden", { configurable: true, value: hidden });
  act(() => { document.dispatchEvent(new Event("visibilitychange")); });
};

afterEach(() => {
  Object.defineProperty(document, "hidden", { configurable: true, value: false });
  vi.useRealTimers(); vi.unstubAllGlobals(); Source.open = []; Source.made = 0; up = true; expire.mockReset();
});

describe("shared live feed", () => {
  it("opens one stream for several components and closes it with the last one", async () => {
    vi.stubGlobal("EventSource", Source);
    const request = makeRequest();
    const ui = (a: boolean, b: boolean) => <>{a && <User id="a" request={request} />}{b && <User id="b" request={request} />}<Bar /></>;
    const view = render(ui(true, true));
    await waitFor(() => expect(Source.made).toBe(1));
    Source.open[0]!.send("snapshot", SNAPSHOT_IDLE);
    for (const id of ["a", "b"]) expect(screen.getByTestId(id)).toHaveAttribute("data-state", "stream");
    expect(screen.getByTestId("bar")).toHaveTextContent("stream");
    view.rerender(ui(true, false));
    expect(Source.open).toHaveLength(1);
    view.rerender(ui(false, false));
    expect(Source.open).toHaveLength(0);
    expect(screen.getByTestId("bar")).toHaveTextContent("closed");
    expect(Source.made).toBe(1);
  });

  it("gives the stream slot back while the tab is hidden and reconnects when it is shown", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("EventSource", Source);
    render(<User id="a" request={makeRequest()} />);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    Source.open[0]!.send("snapshot", SNAPSHOT_IDLE);
    hide(true);
    await act(async () => { await vi.advanceTimersByTimeAsync(HIDDEN_RELEASE_MS - 100); });
    expect(Source.open).toHaveLength(1);          // a short switch keeps the stream
    await act(async () => { await vi.advanceTimersByTimeAsync(200); });
    expect(Source.open).toHaveLength(0);
    hide(false);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(Source.open).toHaveLength(1);
  });

  it("a page that was frozen while hidden does not bring its old numbers back as current", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("EventSource", Source);
    let answers = true;
    render(<User id="a" request={(async () => (answers ? { ok: true, data: SNAPSHOT_IDLE } : new Promise(() => {}))) as never} />);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(screen.getByTestId("a")).toHaveAttribute("data-snap", "true");
    hide(true);
    vi.setSystemTime(Date.now() + 600_000);   // ten minutes pass, but no timer of the page runs
    answers = false;
    await act(async () => { hide(false); });
    expect(screen.getByTestId("a")).toHaveAttribute("data-snap", "false");
    expect(screen.getByTestId("a")).toHaveAttribute("data-state", "connecting");
  });

  it("polls at once when the stream is refused, drops the snapshot when polling fails and counts the recovery", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("EventSource", Source);
    render(<User id="a" request={makeRequest()} />);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    const cell = screen.getByTestId("a");
    await act(async () => { Source.open[0]!.onerror!(); await vi.advanceTimersByTimeAsync(1); });
    expect(cell).toHaveAttribute("data-state", "polling");
    expect(cell).toHaveAttribute("data-snap", "true");
    up = false;
    await act(async () => { await vi.advanceTimersByTimeAsync(1100); });
    expect(cell).toHaveAttribute("data-state", "unavailable");
    expect(cell).toHaveAttribute("data-snap", "false");
    expect(cell).toHaveAttribute("data-epoch", "0");
    up = true;
    await act(async () => { await vi.advanceTimersByTimeAsync(1100); });
    expect(cell).toHaveAttribute("data-state", "polling");
    expect(cell).toHaveAttribute("data-epoch", "1");
    expect(expire).not.toHaveBeenCalled();
  });

  it("ends the session once when the server ends it", async () => {
    vi.stubGlobal("EventSource", Source);
    const request = makeRequest();
    render(<><User id="a" request={request} /><User id="b" request={request} /></>);
    await waitFor(() => expect(Source.made).toBe(1));
    Source.open[0]!.send("end", { reason: "session_ended" });
    expect(screen.getByTestId("b")).toHaveAttribute("data-state", "ended");
    expect(expire).toHaveBeenCalledTimes(1);
  });
});
